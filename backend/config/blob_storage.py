from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from vercel.blob import BlobNotFoundError
from vercel.blob.sync import delete_blob, get_blob, head_blob, put_blob


@deconstructible
class VercelBlobStorage(Storage):
    """Private Vercel Blob storage for uploaded maintenance evidence."""

    access = "private"

    def _open(self, name, mode="rb"):
        if mode not in {"r", "rb"}:
            raise ValueError("Vercel Blob files can only be opened for reading.")
        result = get_blob(name, access=self.access)
        return ContentFile(result.body, name=name)

    def _save(self, name, content):
        content.open("rb")
        body = content.read()
        result = put_blob(
            name,
            body,
            access=self.access,
            content_length=len(body),
            content_type=getattr(content, "content_type", None),
        )
        return result.pathname

    def delete(self, name):
        if name:
            delete_blob(name)

    def exists(self, name):
        try:
            head_blob(name)
        except BlobNotFoundError:
            return False
        return True

    def size(self, name):
        return head_blob(name).size

    def url(self, name):
        return head_blob(name).url
