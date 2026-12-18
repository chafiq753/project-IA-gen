export type Verdict = "vrai" | "faux" | "trompeur" | "non_verifiable";

export type Citation = {
  url: string;
  title: string;
  source_type: "fact_checker" | "official" | "encyclopedia" | "social" | "other";
  quote: string;
};

export type ClaimVerdict = {
  claim: string;
  claim_fr: string;
  verdict: Verdict;
  confidence: number | null;
  explanation: string;
  citations: Citation[];
};

export type Provenance = {
  c2pa: {
    status: "absent" | "valid" | "invalid" | "unreadable";
    trusted?: boolean;
    issuer?: string | null;
  };
  ai_signals: string[];
  note: string;
};

export type VerifyResult = {
  full_text: string;
  verdicts: ClaimVerdict[];
  ignored_claims: number;
  forensics: { status: string; provenance?: Provenance };
};
