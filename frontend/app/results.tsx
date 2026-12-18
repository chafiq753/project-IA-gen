import type { Citation, ClaimVerdict, Provenance, Verdict, VerifyResult } from "./types";

const VERDICTS: Record<Verdict, { label: string; style: string }> = {
  vrai: { label: "Vrai", style: "bg-green-800" },
  faux: { label: "Faux", style: "bg-red-800" },
  trompeur: { label: "Trompeur", style: "bg-amber-800" },
  non_verifiable: { label: "Non vérifiable", style: "bg-neutral-600" },
};

const SOURCES: Record<Citation["source_type"], string> = {
  fact_checker: "fact-checker",
  official: "source officielle",
  encyclopedia: "encyclopédie",
  social: "réseau social",
  other: "autre source",
};

const C2PA: Record<Provenance["c2pa"]["status"], string> = {
  absent: "aucun manifeste",
  valid: "signature valide",
  invalid: "signature invalide, fichier modifié après signature",
  unreadable: "illisible",
};

function Claim({ item }: { item: ClaimVerdict }) {
  const verdict = VERDICTS[item.verdict];
  return (
    <li className="border-t border-neutral-300 py-6">
      <h3 className="text-lg font-semibold">{item.claim_fr}</h3>
      {item.claim !== item.claim_fr && (
        <p dir="auto" className="mt-1 text-neutral-700">{item.claim}</p>
      )}
      <p className="mt-3 flex flex-wrap items-center gap-3">
        <span className={`px-3 py-1 font-semibold text-white ${verdict.style}`}>
          {verdict.label}
        </span>
        {item.confidence !== null && (
          <span className="text-sm text-neutral-600">
            confiance estimée par le modèle : {Math.round(item.confidence * 100)} %
          </span>
        )}
      </p>
      <p className="mt-3 max-w-prose">{item.explanation}</p>
      {item.citations.map((c, i) => (
        <figure key={i} className="mt-4">
          <blockquote dir="auto" className="border-s-2 border-neutral-400 ps-3">
            {c.quote}
          </blockquote>
          <figcaption className="mt-1 text-sm text-neutral-600">
            <a
              href={c.url}
              target="_blank"
              rel="noopener noreferrer"
              className="break-words text-blue-800 underline"
            >
              {c.title || c.url}
            </a>{" "}
            ({SOURCES[c.source_type]})
          </figcaption>
        </figure>
      ))}
    </li>
  );
}

export function Results({ result }: { result: VerifyResult }) {
  const provenance = result.forensics.provenance;
  return (
    <>
      <h2 className="text-xl font-bold">Verdicts</h2>
      {result.verdicts.length > 0 ? (
        <ol className="mt-4">
          {result.verdicts.map((v, i) => <Claim key={i} item={v} />)}
        </ol>
      ) : (
        <p className="mt-4">Aucune affirmation vérifiable n&apos;a été trouvée.</p>
      )}
      {result.ignored_claims > 0 && (
        <p className="text-sm text-neutral-600">
          {result.ignored_claims} affirmation(s) supplémentaire(s) non traitée(s).
        </p>
      )}

      {provenance && (
        <section className="border-t border-neutral-300 py-6">
          <h2 className="text-xl font-bold">Origine déclarée du fichier</h2>
          <p className="mt-3">
            C2PA : {C2PA[provenance.c2pa.status]}
            {provenance.c2pa.issuer &&
              ` ; signataire : ${provenance.c2pa.issuer} (${provenance.c2pa.trusted ? "reconnu" : "non reconnu"})`}
            .
          </p>
          <p>
            {provenance.ai_signals.length > 0
              ? `Indices d'IA déclarés : ${provenance.ai_signals.join(" ; ")}.`
              : "Aucun indice d'IA déclaré."}
          </p>
          <p className="mt-2 text-sm text-neutral-600">{provenance.note}</p>
          {result.forensics.status === "provenance_seule" && (
            <p className="mt-2 text-sm text-neutral-600">
              Aucun détecteur d&apos;image ou de voix générée n&apos;a été appliqué.
            </p>
          )}
        </section>
      )}

      {result.full_text && (
        <details className="border-t border-neutral-300 py-6">
          <summary className="cursor-pointer font-semibold">Texte analysé</summary>
          <p dir="auto" className="mt-3 whitespace-pre-wrap">{result.full_text}</p>
        </details>
      )}
    </>
  );
}
