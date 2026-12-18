import { proxyToBackend } from "../../proxy-backend";

export async function POST(request: Request) {
  return proxyToBackend(request, "/verify");
}
