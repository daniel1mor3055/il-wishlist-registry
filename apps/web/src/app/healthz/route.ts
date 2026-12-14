// Liveness of the web process only; never calls the API.
export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ ok: true });
}
