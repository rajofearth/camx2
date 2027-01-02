import { guardLocalRequest } from "@/app/lib/local-api";
import { evidenceModeEnabled } from "@/lib/video-analysis/providers/evidence-mode";
import { runtimeHealth } from "@/app/lib/local-runtime";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export async function GET(request: Request) {
  const rejected = guardLocalRequest(request);
  if (rejected) return rejected;
  const status = await runtimeHealth();
  const evidence = evidenceModeEnabled();
  const localAi = !evidence && process.env.CAMX2_LOCAL_AI === "1";
  const probe = async (url: string) => {
    try {
      return (
        await fetch(url + "/health", {
          signal: AbortSignal.timeout(1500),
          redirect: "error",
          cache: "no-store",
        })
      ).ok;
    } catch {
      return false;
    }
  };
  const [vision, embedding] = localAi
    ? await Promise.all([
        probe(process.env.CAMX2_VLM_URL ?? "http://vlm:8080"),
        probe(process.env.CAMX2_EMBED_URL ?? "http://embedding:8080"),
      ])
    : [false, false];
  const ready = status.ready && (!localAi || (vision && embedding));
  return Response.json(
    {
      ...status,
      ready,
      localAi: localAi ? { vision, embedding } : null,
      evidenceMode: evidence
        ? { detector: status.models.yolo26, generative: false }
        : null,
    },
    {
      status: ready ? 200 : 503,
      headers: { "Cache-Control": "no-store" },
    },
  );
}
