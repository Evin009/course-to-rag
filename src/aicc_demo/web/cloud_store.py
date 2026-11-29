"""ProjectStore on Firestore, for the cloud deployment.

Layout: projects/{project_id} holds the project; projects/{id}/links/{link_id}
holds one table row each. Rows are separate documents because several
Cloud Run job tasks update their own rows at the same time.
"""
from aicc_demo.web.store import new_link, new_project, now

# A runner that hasn't checked in for this long is shown as offline.
RUNNER_ONLINE_SECONDS = 90


class FirestoreProjectStore:
    def __init__(self, client=None, collection: str = "projects"):
        if client is None:
            from google.cloud import firestore

            client = firestore.Client()
        self.db = client
        self.projects = client.collection(collection)

    def _links(self, project_id: str):
        return self.projects.document(project_id).collection("links")

    def _assemble(self, snapshot) -> dict:
        project = {**snapshot.to_dict(), "id": snapshot.id}
        links = [{**link.to_dict(), "id": link.id} for link in self._links(snapshot.id).stream()]
        project["links"] = sorted(links, key=lambda link: link.get("position", 0))
        return project

    def all(self) -> list[dict]:
        return sorted((self._assemble(s) for s in self.projects.stream()), key=lambda p: -p["created_at"])

    def get(self, project_id: str) -> dict | None:
        snapshot = self.projects.document(project_id).get()
        return self._assemble(snapshot) if snapshot.exists else None

    def create(self, name: str, url: str, slug: str, course_key: str | None = None, owner: str | None = None) -> dict:
        project = new_project(name, url, slug, course_key, owner)
        fields = {k: v for k, v in project.items() if k not in ("id", "links")}
        self.projects.document(project["id"]).set(fields)
        return project

    def delete(self, project_id: str) -> bool:
        ref = self.projects.document(project_id)
        if not ref.get().exists:
            return False
        for link in self._links(project_id).stream():
            link.reference.delete()
        ref.delete()
        return True

    def update_scan(self, project_id: str, **fields) -> None:
        ref = self.projects.document(project_id)
        if ref.get().exists:
            ref.update({f"scan.{key}": value for key, value in fields.items()})

    def replace_links(self, project_id: str, found: list[dict]) -> None:
        """Store a fresh scan, keeping status and PDFs of rows found before."""
        existing = {link["course_url"]: link for link in (self.get(project_id) or {"links": []})["links"]}
        batch = self.db.batch()
        kept = set()
        for position, row in enumerate(found, 1):
            old = existing.get(row["course_url"])
            if old:
                kept.add(old["id"])
                batch.update(self._links(project_id).document(old["id"]), {"position": position, **row})
            else:
                link = new_link(row, position)
                batch.set(self._links(project_id).document(link.pop("id")), link)
        for link in existing.values():
            if link["id"] not in kept:
                batch.delete(self._links(project_id).document(link["id"]))
        batch.commit()

    def update_link(self, project_id: str, link_id: str, **fields) -> None:
        self._links(project_id).document(link_id).update(fields)

    # ---------- work for the local runner (see web/runner.py) ----------

    def enqueue_for_runner(self, project_id: str, link_id: str, text_only: bool) -> None:
        self.db.collection("runner_queue").document(link_id).set(
            {"project_id": project_id, "link_id": link_id, "text_only": text_only, "created_at": now()}
        )

    def runner_entries(self) -> list[dict]:
        """Queued courses no runner has claimed yet, oldest first."""
        entries = [snapshot.to_dict() for snapshot in self.db.collection("runner_queue").stream()]
        return sorted((e for e in entries if not e.get("claimed_by")), key=lambda entry: entry["created_at"])

    # The runner (claim) and the Skip YouTube button (take) race for the same
    # entry. Each writes only if the entry is unchanged since it read it, so
    # exactly one of them wins.
    def _unclaimed(self, link_id: str):
        ref = self.db.collection("runner_queue").document(link_id)
        snapshot = ref.get()
        if not snapshot.exists or snapshot.to_dict().get("claimed_by"):
            return ref, None
        return ref, self.db.write_option(last_update_time=snapshot.update_time)

    def claim_runner_entry(self, link_id: str, host: str) -> bool:
        """Mark the entry as being run; it stays in the queue until finished, so a crash reruns it."""
        from google.api_core.exceptions import FailedPrecondition, NotFound

        ref, option = self._unclaimed(link_id)
        if option is None:
            return False
        try:
            ref.update({"claimed_by": host, "claimed_at": now()}, option=option)
        except (FailedPrecondition, NotFound):
            return False
        return True

    def take_runner_entry(self, link_id: str) -> bool:
        """Remove an entry no runner has started, for running it in the cloud instead."""
        from google.api_core.exceptions import FailedPrecondition, NotFound

        ref, option = self._unclaimed(link_id)
        if option is None:
            return False
        try:
            ref.delete(option=option)
        except (FailedPrecondition, NotFound):
            return False
        return True

    def release_runner_claims(self) -> None:
        """At runner start: claims left by a runner that crashed or was stopped go back in the queue."""
        for snapshot in self.db.collection("runner_queue").stream():
            if snapshot.to_dict().get("claimed_by"):
                snapshot.reference.update({"claimed_by": None, "claimed_at": None})

    def finish_runner_entry(self, link_id: str) -> None:
        self.db.collection("runner_queue").document(link_id).delete()

    def runner_heartbeat(self, host: str, busy_with: str | None) -> None:
        self.db.collection("runner_status").document("local").set(
            {"host": host, "busy_with": busy_with, "last_seen": now()}
        )

    def runner_status(self) -> dict:
        snapshot = self.db.collection("runner_status").document("local").get()
        status = snapshot.to_dict() if snapshot.exists else {"host": None, "busy_with": None, "last_seen": None}
        status["online"] = bool(status["last_seen"]) and now() - status["last_seen"] < RUNNER_ONLINE_SECONDS
        return status
