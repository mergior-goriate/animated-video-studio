#!/usr/bin/env python3
"""Identity-lock and shot-to-shot character continuity for AVS prompt packages."""
from __future__ import annotations
import copy, re
from typing import Any

IDENTITY_FIELDS = ("appearance","silhouette","proportions","face","hair","costume","palette","accessories","signature_features","reference_asset_id")
PERFORMANCE_FIELDS = {"pose","expression","emotion","gaze","action","gesture"}
IDENTITY_OVERRIDE_FIELDS = set(IDENTITY_FIELDS) | {"description","name","character_id"}

def character_id(anchor: dict[str, Any]) -> str:
    explicit = anchor.get("character_id")
    if explicit is not None:
        return explicit
    return re.sub(r"[^a-z0-9]+","-",anchor["name"].strip().lower()).strip("-")

def validate_character_anchors(anchors: Any) -> list[str]:
    if not isinstance(anchors,list): return ["visual_bible.character_anchors must be an array."]
    errors=[]; seen=set()
    for index, anchor in enumerate(anchors):
        label=f"visual_bible.character_anchors[{index}]"
        if not isinstance(anchor,dict):
            errors.append(f"{label} must be an object."); continue
        if not isinstance(anchor.get("name"),str) or not anchor["name"].strip():
            errors.append(f"{label}.name must be a non-empty string."); continue
        if not isinstance(anchor.get("description"),str) or not anchor["description"].strip():
            errors.append(f"{label}.description must be a non-empty string."); continue
        cid=character_id(anchor)
        if not isinstance(cid,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}",cid):
            errors.append(f"{label}.character_id must be a safe identifier.")
        elif cid in seen: errors.append(f"Duplicate character_id: {cid}")
        seen.add(cid)
        for field in IDENTITY_FIELDS:
            if field in anchor and (not isinstance(anchor[field],str) or not anchor[field].strip()):
                errors.append(f"{label}.{field} must be a non-empty string.")
        for field in ("negative_constraints","continuity_rules"):
            if field in anchor and (not isinstance(anchor[field],list) or any(not isinstance(x,str) or not x.strip() for x in anchor[field])):
                errors.append(f"{label}.{field} must be an array of non-empty strings.")
    return errors

def _resolve_character_refs(visual: dict[str,Any], anchors: list[dict[str,Any]], shot_id: str) -> list[dict[str,Any]]:
    refs=visual.get("character_ids",visual.get("characters",[]))
    if refs is None: refs=[]
    if not isinstance(refs,list) or any(not isinstance(x,str) or not x.strip() for x in refs):
        raise ValueError(f"Shot {shot_id}: visual.character_ids must be an array of character IDs or names.")
    index={}
    for anchor in anchors:
        index[character_id(anchor)]=anchor
        index[anchor["name"].casefold()]=anchor
    resolved=[]
    for ref in refs:
        anchor=index.get(ref.casefold())
        if anchor is None: raise ValueError(f"Shot {shot_id}: unknown character reference {ref!r}.")
        if anchor not in resolved: resolved.append(anchor)
    return resolved

def apply_character_consistency(document: dict[str,Any], visual_bible: dict[str,Any]) -> dict[str,Any]:
    """Enrich explicitly tagged character appearances; never infer a character from narration."""
    result=copy.deepcopy(document)
    anchors=visual_bible.get("character_anchors",[])
    errors=validate_character_anchors(anchors)
    if errors: raise ValueError("\n".join(errors))
    anchor_index={character_id(a):a for a in anchors}
    appearances={cid:[] for cid in anchor_index}
    blocked=[]
    shots=result.get("storyboard",{}).get("shots",[])
    for shot in shots:
        visual=shot.get("visual",{})
        if not isinstance(visual,dict): continue
        shot_id=shot.get("shot_id","unknown")
        refs=_resolve_character_refs(visual,anchors,shot_id)
        if not refs: continue
        performance=visual.get("character_performance",{})
        if not isinstance(performance,dict): raise ValueError(f"Shot {shot_id}: character_performance must be an object.")
        unknown=set(performance)-PERFORMANCE_FIELDS
        if unknown: raise ValueError(f"Shot {shot_id}: unsupported character_performance field(s): {', '.join(sorted(unknown))}.")
        identity_overrides=visual.get("character_identity_overrides",{})
        if identity_overrides:
            if not isinstance(identity_overrides,dict): raise ValueError(f"Shot {shot_id}: character_identity_overrides must be an object.")
            for ref,values in identity_overrides.items():
                if not isinstance(values,dict): raise ValueError(f"Shot {shot_id}: identity override for {ref} must be an object.")
                forbidden=set(values)&IDENTITY_OVERRIDE_FIELDS
                if forbidden: raise ValueError(f"Shot {shot_id}: identity-locked fields cannot be overridden: {', '.join(sorted(forbidden))}.")
        package=visual.get("prompt_package")
        if not isinstance(package,dict): continue
        blocks=[]; entries=[]
        for anchor in refs:
            cid=character_id(anchor); appearances[cid].append(shot_id)
            traits=[anchor["description"]]
            traits.extend(f"{field.replace('_',' ')}: {anchor[field]}" for field in IDENTITY_FIELDS if field in anchor and field!="reference_asset_id")
            if anchor.get("reference_asset_id"): traits.append("Use approved reference asset ID: "+anchor["reference_asset_id"])
            traits.extend(anchor.get("continuity_rules",[]))
            block=f'{anchor["name"]} [identity lock {cid}]: '+"; ".join(traits)
            blocks.append(block)
            entries.append({"character_id":cid,"name":anchor["name"],"reference_asset_id":anchor.get("reference_asset_id"),
              "identity_locked_fields":[f for f in IDENTITY_FIELDS if f in anchor]})
        dynamic="Allowed shot-specific performance (identity unchanged): "+", ".join(f"{k}={v}" for k,v in sorted(performance.items())) if performance else "Keep the approved pose and performance description; do not invent a new identity."
        constraint="CHARACTER IDENTITY LOCKS:\n" + "\n".join(blocks) + "\n" + dynamic + "\nDo not redesign, age, recolour, re-proportion, replace costume, alter facial structure or add/remove signature accessories between shots."
        package["image_prompt"] += "\n\n"+constraint
        package["motion_prompt"] += "\n\n"+constraint
        package["negative_prompt"] += ", character redesign, identity drift, face drift, costume variation, proportion changes, palette drift, missing signature accessories, duplicate character"
        package.setdefault("continuity_constraints",[]).append(constraint)
        package["character_consistency"]={"status":"identity_locked","characters":entries,
          "allowed_performance_fields":sorted(PERFORMANCE_FIELDS),"identity_changes_allowed":False}
    report={"engine":"Character Style Consistency Engine","version":"1.0",
      "identity_policy":"explicit_character_references_only","identity_changes_allowed":False,
      "characters":[{"character_id":cid,"name":anchor_index[cid]["name"],
       "appearance_shots":list(dict.fromkeys(appearances[cid])),
       "appearance_count":len(set(appearances[cid]))} for cid in anchor_index],
      "unreferenced_characters":[cid for cid,shots_for_char in appearances.items() if not shots_for_char],
      "human_review_required":True,"automated_visual_identity_verification":False}
    result["character_consistency"]=report
    return result
