"use client";

import { type FormEvent, useState } from "react";
import { Results } from "./results";
import type { VerifyResult } from "./types";

const MAX_BYTES = 200 * 1024 ** 2;

async function post(path: string, init: RequestInit) {
  const response = await fetch(path, { method: "POST", ...init });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string" ? body.detail : `Erreur ${response.status}.`,
    );
  }
  return response;
}

export default function Home() {
  const [busy, setBusy] = useState<"verify" | "report" | null>(null);
  const [error, setError] = useState("");
  const [result, setResult] = useState<VerifyResult | null>(null);

  async function run(step: "verify" | "report", action: () => Promise<void>) {
    setBusy(step);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur inconnue.");
    } finally {
      setBusy(null);
    }
  }

  function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const file = data.get("file") as File;
    const hasFile = file.size > 0;
    if (!hasFile) data.delete("file");
    if (!hasFile && !String(data.get("text")).trim()) {
      setError("Collez un texte ou choisissez un fichier.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setError("Fichier trop volumineux (200 Mo maximum).");
      return;
    }
    setResult(null);
    void run("verify", async () => {
      setResult(await (await post("/api/verify", { body: data })).json());
    });
  }

  function download() {
    void run("report", async () => {
      const response = await post("/api/report", {
        headers: { "content-type": "application/json" },
        body: JSON.stringify(result),
      });
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "rapport-verification.pdf";
      link.click();
      URL.revokeObjectURL(url);
    });
  }

  return (
    <main className="mx-auto max-w-3xl px-5 py-10">
      <h1 className="text-3xl font-bold">FactCheck Agent</h1>
      <p className="mt-2 text-neutral-700">
        Vérifiez un post en arabe, en darija, en français ou en anglais.
      </p>

      <form onSubmit={verify} className="mt-8 space-y-5">
        <div>
          <label htmlFor="text" className="font-semibold">Texte du post</label>
          <textarea
            id="text"
            name="text"
            dir="auto"
            rows={5}
            maxLength={20000}
            className="mt-1 block w-full border border-neutral-500 p-3"
          />
        </div>
        <div>
          <label htmlFor="file" className="font-semibold">
            Image, vidéo ou audio (facultatif)
          </label>
          <input
            id="file"
            name="file"
            type="file"
            accept="image/*,video/*,audio/*"
            className="mt-1 block w-full file:me-3 file:border file:border-neutral-500 file:bg-neutral-100 file:px-3 file:py-2"
          />
        </div>
        <p className="text-sm text-neutral-600">
          Le texte est envoyé à l&apos;API Gemini, qui peut le réutiliser :
          n&apos;envoyez que du contenu public.
        </p>
        <button
          type="submit"
          disabled={busy !== null}
          className="bg-blue-900 px-5 py-3 font-semibold text-white disabled:opacity-60"
        >
          {busy === "verify" ? "Vérification en cours…" : "Vérifier"}
        </button>
      </form>

      <div aria-live="polite" className="mt-8">
        {busy === "verify" && (
          <p>Recherche et lecture des sources : environ une minute, plus pour une vidéo.</p>
        )}
        {error && <p className="border-s-4 border-red-800 ps-3 text-red-800">{error}</p>}
        {result && (
          <>
            <Results result={result} />
            <button
              type="button"
              onClick={download}
              disabled={busy !== null}
              className="border border-blue-900 px-5 py-3 font-semibold text-blue-900 disabled:opacity-60"
            >
              {busy === "report" ? "Création du PDF…" : "Télécharger le rapport PDF"}
            </button>
          </>
        )}
      </div>
    </main>
  );
}
