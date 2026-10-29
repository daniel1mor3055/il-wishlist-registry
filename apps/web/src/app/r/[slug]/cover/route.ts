import { apiFetch, proxyImage } from "@/lib/bff";

/** Same-origin cover bytes. The browser never learns the API origin. */
export async function GET(
  request: Request,
  { params }: { params: Promise<{ slug: string }> },
) {
  const { slug } = await params;
  const version = new URL(request.url).searchParams.get("v");
  const query = version ? `?v=${encodeURIComponent(version)}` : "";
  const upstream = await apiFetch(
    `/api/v1/public/registries/${encodeURIComponent(slug)}/cover${query}`,
    { method: "GET" },
  );
  return proxyImage(upstream);
}
