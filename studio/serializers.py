from rest_framework import serializers

from video_generator.models import Asset, GenerationJob


class AssetSerializer(serializers.ModelSerializer):
    url = serializers.CharField(read_only=True)
    download_url = serializers.CharField(read_only=True)

    class Meta:
        model = Asset
        fields = ("id", "kind", "title", "url", "download_url", "is_demo", "size", "created_at")


class JobSerializer(serializers.ModelSerializer):
    result = serializers.SerializerMethodField()

    class Meta:
        model = GenerationJob
        fields = ("id", "kind", "status", "progress", "message", "is_demo", "provider", "created_at", "result")

    def get_result(self, job):
        a = job.result_asset
        if job.status != GenerationJob.SUCCEEDED or a is None:
            return None
        out = {"id": a.id, "kind": a.kind, "title": a.title, "url": a.url, "download_url": a.download_url, "is_demo": a.is_demo}
        if a.kind == "script":
            out["data"] = a.data
            out["text"] = a.text[:30000]
        return out
