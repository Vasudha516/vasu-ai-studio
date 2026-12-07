"""Owner-only file serving with HTTP Range support (needed for video seeking on Android/Safari)."""
import mimetypes
import os

from django.http import FileResponse, HttpResponse, StreamingHttpResponse

CHUNK = 64 * 1024


def _iter_range(fh, length):
    try:
        remaining = length
        while remaining > 0:
            chunk = fh.read(min(CHUNK, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        fh.close()


def serve_file(request, path, filename, download=False):
    content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    size = os.path.getsize(path)
    disposition = "attachment" if download else "inline"
    range_header = request.headers.get("Range", "")
    if range_header.startswith("bytes=") and not download:
        try:
            start_s, end_s = range_header[6:].split(",")[0].split("-", 1)
            if start_s == "":
                start, end = max(0, size - int(end_s)), size - 1
            else:
                start = int(start_s)
                end = int(end_s) if end_s else size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                raise ValueError
        except ValueError:
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        fh = open(path, "rb")
        fh.seek(start)
        resp = StreamingHttpResponse(_iter_range(fh, end - start + 1), status=206, content_type=content_type)
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
        resp["Content-Length"] = str(end - start + 1)
    else:
        resp = FileResponse(open(path, "rb"), content_type=content_type)
        resp["Content-Length"] = str(size)
    resp["Accept-Ranges"] = "bytes"
    resp["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    resp["Cache-Control"] = "private, max-age=0, must-revalidate"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
