import { NextResponse } from "next/server";

/** Relative Location: the browser resolves it against the public host. */
export function redirectTo(path: string, status = 303): NextResponse {
  return new NextResponse(null, { status, headers: { Location: path } });
}
