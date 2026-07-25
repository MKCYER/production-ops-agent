# Kubernetes example

These manifests are deliberately explicit learning examples rather than a complete
production platform.

Prerequisites:

- NVIDIA device plugin and a GPU-capable node for vLLM
- an external PostgreSQL database
- a Phoenix service at the ConfigMap endpoint
- an image registry containing the application image

Before applying:

1. Pin all container images by immutable tag or digest.
2. Change the application image in `app.yaml`.
3. Change the model and GPU/memory resources in `vllm.yaml`.
4. Create `ops-agent-secrets` using your secret manager; do not commit a real secret file.
5. Run the LangGraph PostgreSQL checkpoint setup as a one-time migration job.

```bash
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f vllm.yaml
kubectl apply -f app.yaml
```

