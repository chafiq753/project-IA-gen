const BACKEND_URL = process.env.BACKEND_URL ?? "http://backend:8000";

/** Relaie la requête au backend, qui n'est pas appelé depuis le navigateur. */
export async function proxyToBackend(request: Request, path: string) {
  try {
    const response = await fetch(`${BACKEND_URL}${path}`, {
      method: "POST",
      headers: { "content-type": request.headers.get("content-type") ?? "" },
      body: request.body,
      // Requis par Node pour envoyer un corps en flux.
      duplex: "half",
    } as RequestInit);
    return new Response(response.body, {
      status: response.status,
      headers: {
        "content-type": response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return Response.json({ detail: "Le backend ne répond pas." }, { status: 503 });
  }
}
