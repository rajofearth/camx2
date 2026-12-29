// Local API boundary, evaluated inside route handlers to avoid Next proxy
// buffering/truncating large multipart video uploads.
export function guardLocalRequest(request: Request): Response | null {
  const host = request.headers.get("host") || "";
  if (!/^(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(host)) return Response.json({error:"Use the local CamX2 address."},{status:403});
  if (request.headers.get("sec-fetch-site") === "cross-site") return Response.json({error:"Cross-site API requests are disabled."},{status:403});
  const origin=request.headers.get("origin");
  if(origin) {
    try { const u=new URL(origin); if(u.host.toLowerCase()!==host.toLowerCase()||!["http:","https:"].includes(u.protocol)) throw Error("origin"); }
    catch { return Response.json({error:"Cross-origin API requests are disabled."},{status:403}); }
  }
  const length=Number(request.headers.get("content-length"));
  if(length>130*1024*1024) return Response.json({error:"Request exceeds the 130 MiB limit."},{status:413});
  return null;
}
