import { guardLocalRequest } from "@/app/lib/local-api";
import { runtimeHealth } from "@/app/lib/local-runtime";
export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export async function GET(request: Request) {
  const rejected = guardLocalRequest(request);
  if (rejected) return rejected;
  const status = await runtimeHealth();
  return Response.json(status, {
    status: status.ready ? 200 : 503,
    headers: { "Cache-Control": "no-store" },
  });
}
