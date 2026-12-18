import json

import c2pa

# Types de source IPTC déclarant l'emploi d'une IA générative.
AI_SOURCE_TYPES = {
    "trainedAlgorithmicMedia": "generated",
    "compositeWithTrainedAlgorithmicMedia": "partial",
}


def read_c2pa(path: str, mime_type: str) -> dict:
    """Lit et valide le manifeste C2PA (Content Credentials) d'un fichier.

    "invalid" signifie que le fichier ou sa signature a changé après signature.
    "trusted" reste faux si le signataire n'est pas sur une liste de confiance.
    """
    # Pas de manifeste distant : un fichier reçu ne doit déclencher aucune requête.
    context = c2pa.Context.from_dict({"verify": {"remote_manifest_fetch": False}})
    try:
        with open(path, "rb") as stream, context:
            with c2pa.Reader(mime_type, stream, context=context) as reader:
                data = json.loads(reader.json())
    except c2pa.C2paError.ManifestNotFound:
        return {"status": "absent"}
    except c2pa.C2paError as exc:
        return {"status": "unreadable", "detail": str(exc)[:200]}

    manifest = data["manifests"][data["active_manifest"]]
    signature = manifest.get("signature_info") or {}
    actions = [
        action
        for assertion in manifest.get("assertions") or []
        if assertion["label"].startswith("c2pa.actions")
        for action in assertion["data"].get("actions", [])
    ]
    source_types = {
        str(a["digitalSourceType"]).rsplit("/", 1)[-1]
        for a in actions
        if a.get("digitalSourceType")
    }
    ai_use = {AI_SOURCE_TYPES[t] for t in source_types if t in AI_SOURCE_TYPES}
    return {
        "status": "invalid" if data["validation_state"] == "Invalid" else "valid",
        "trusted": data["validation_state"] == "Trusted",
        "problems": [s["code"] for s in data.get("validation_status") or []],
        "issuer": signature.get("issuer"),
        "signed_at": signature.get("time"),
        "generator": manifest.get("claim_generator"),
        "actions": [a["action"] for a in actions],
        "ai_use": "generated" if "generated" in ai_use else next(iter(ai_use), None),
    }
