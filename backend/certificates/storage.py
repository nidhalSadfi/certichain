"""Keeps certificate PDFs in the database: free hosts wipe their disk, and one backup then covers everything."""
from django.core.files.base import ContentFile
from django.core.files.storage import Storage


class DatabaseStorage(Storage):
    """Files have no address: they can only be read through the permission-checked views."""

    @property
    def files(self):
        from .models import StoredFile

        return StoredFile.objects

    def _open(self, name, mode="rb"):
        content = self.files.filter(name=name).values_list("content", flat=True).first()
        if content is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(content), name=name)

    def _save(self, name, content):
        self.files.create(name=name, content=content.read())
        return name

    def exists(self, name):
        return self.files.filter(name=name).exists()

    def delete(self, name):
        self.files.filter(name=name).delete()

    def size(self, name):
        return len(self._open(name))
