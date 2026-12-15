"use client";

import { ExternalLink, FileCheck2, FlaskConical } from "lucide-react";
import type { ClaimItem } from "@/lib/types";

interface Scorecard7Props {
  claim: ClaimItem;
}

const LADDER_LABELS: Record<string, { label: string; tone: string }> = {
  meta_analysis: { label: "Tier 1 · Meta-Analysis / Review", tone: "emerald" },
  human_rct: { label: "Tier 2 · Human RCT", tone: "emerald" },
  observational_cohort: { label: "Tier 3 · Observational Cohort", tone: "amber" },
  case_control_cross_sectional: { label: "Tier 4 · Case-Control / Cross-Sectional", tone: "amber" },
  animal_in_vivo: { label: "Tier 5 · Animal Study (Mouse/Worm)", tone: "rose" },
  in_vitro_cell: { label: "Tier 6 · Cell / In Vitro", tone: "rose" },
  anecdote_or_none: { label: "Tier 7 · Anecdote / No Evidence", tone: "rose" },
};

function pillClass(tone: string): string {
  switch (tone) {
    case "emerald":
      return "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30";
    case "sky":
      return "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30";
    case "amber":
      return "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30";
    case "rose":
      return "bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/30";
    default:
      return "bg-slate-800 text-slate-300 ring-1 ring-slate-700";
  }
}

export function Scorecard7({ claim }: Scorecard7Props) {
  const r = claim.rubric_7_categories;
  if (!r || !r.evidence_ladder) {
    return <p className="text-xs text-slate-400">Rubric details unavailable.</p>;
  }

  const ladder = LADDER_LABELS[r.evidence_ladder.tier] || {
    label: r.evidence_ladder.tier,
    tone: "slate",
  };

  const rows = [
    {
      num: "1",
      title: "Where on the Evidence Ladder?",
      badge: ladder.label,
      tone: ladder.tone,
      detail: r.evidence_ladder.summary,
    },
    {
      num: "2",
      title: "Linked, or Proven to Cause?",
      badge: `${r.causality.status.replaceAll("_", " ")}${
        r.causality.overstated_by_video ? " · Overstated" : ""
      }`,
      tone:
        r.causality.status === "proven_causal"
          ? "emerald"
          : r.causality.overstated_by_video
            ? "rose"
            : "amber",
      detail: `${r.causality.summary} (Confounder risk: ${r.causality.confounder_risk})`,
    },
    {
      num: "3",
      title: "Relative or Absolute Risk?",
      badge: r.risk_framing.framing_type.replaceAll("_", " "),
      tone:
        r.risk_framing.framing_type === "absolute_shown"
          ? "emerald"
          : r.risk_framing.framing_type === "relative_only_misleading"
            ? "rose"
            : "sky",
      detail: [
        r.risk_framing.summary,
        r.risk_framing.relative_metric ? `Relative: ${r.risk_framing.relative_metric}` : null,
        r.risk_framing.absolute_metric ? `Absolute: ${r.risk_framing.absolute_metric}` : null,
        r.risk_framing.nnt ? `NNT: ${r.risk_framing.nnt}` : null,
      ]
        .filter(Boolean)
        .join(" · "),
    },
    {
      num: "4",
      title: "Big Enough to Find Anything?",
      badge: `${r.statistical_power.rating.replaceAll("_", " ")}${
        r.statistical_power.sample_size_n ? ` (n=${r.statistical_power.sample_size_n})` : ""
      }`,
      tone:
        r.statistical_power.rating === "well_powered"
          ? "emerald"
          : r.statistical_power.rating === "moderate"
            ? "amber"
            : "rose",
      detail: [
        r.statistical_power.summary,
        r.statistical_power.duration ? `Duration: ${r.statistical_power.duration}` : null,
      ]
        .filter(Boolean)
        .join(" · "),
    },
    {
      num: "5",
      title: "Marker or Real Outcome?",
      badge: r.outcome_type.classification.replaceAll("_", " "),
      tone:
        r.outcome_type.classification === "hard_clinical_outcome"
          ? "emerald"
          : r.outcome_type.classification === "validated_surrogate"
            ? "sky"
            : "amber",
      detail: `Endpoint: ${r.outcome_type.measured_endpoint}. ${r.outcome_type.summary}`,
    },
    {
      num: "6",
      title: "Repeated by Others?",
      badge: r.replication.status.replaceAll("_", " "),
      tone:
        r.replication.status === "replicated_consensus"
          ? "emerald"
          : r.replication.status === "mixed_or_conflicting"
            ? "amber"
            : "rose",
      detail: `${r.replication.summary} ${r.replication.citation_context ? `(${r.replication.citation_context})` : ""}`,
    },
    {
      num: "7",
      title: "Raw Data Shown?",
      badge: r.raw_data_transparency.video_shows_data
        ? "Data Shown in Video"
        : r.raw_data_transparency.study_open_access
          ? "Not in Video · Open-Access Study"
          : "No Raw Data Shown",
      tone: r.raw_data_transparency.video_shows_data
        ? "emerald"
        : r.raw_data_transparency.study_open_access
          ? "amber"
          : "rose",
      detail: r.raw_data_transparency.summary,
    },
  ];

  return (
    <div className="mt-4 space-y-4 border-t border-slate-800 pt-4">
      <div className="rounded-lg bg-slate-950/70 p-3 text-xs leading-relaxed text-slate-300">
        <span className="font-semibold text-slate-100">Synthesis: </span>
        {claim.overall_explanation}
      </div>

      <div className="divide-y divide-slate-800/80 rounded-lg border border-slate-800 bg-slate-950/40">
        {rows.map((row) => (
          <div key={row.num} className="p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-800 text-[11px] font-semibold text-slate-300">
                  {row.num}
                </span>
                <span className="text-xs font-semibold text-slate-100">{row.title}</span>
              </div>
              <span
                className={`rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${pillClass(
                  row.tone
                )}`}
              >
                {row.badge}
              </span>
            </div>
            <p className="mt-1.5 pl-7 text-xs leading-relaxed text-slate-400">{row.detail}</p>
          </div>
        ))}
      </div>

      <div>
        <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-200">
          <FlaskConical className="h-3.5 w-3.5 text-emerald-400" />
          <span>Matched Longevity Studies ({claim.studies.length})</span>
        </div>
        {claim.studies.length === 0 ? (
          <p className="text-xs text-slate-500">
            No matching peer-reviewed studies were retrieved for this claim.
          </p>
        ) : (
          <div className="space-y-2">
            {claim.studies.map((st) => (
              <a
                key={st.id}
                href={st.url || "#"}
                target="_blank"
                rel="noopener noreferrer"
                className="block rounded-lg border border-slate-800 bg-slate-950/60 p-3 transition hover:border-emerald-500/40 hover:bg-slate-900"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-medium text-slate-100">{st.title}</p>
                  <ExternalLink className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  {st.year && <span>{st.year}</span>}
                  {st.journal && <span>· {st.journal}</span>}
                  {st.study_type && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-300">
                      {st.study_type}
                    </span>
                  )}
                  {st.citation_count !== null && <span>· {st.citation_count} citations</span>}
                  {st.is_open_access && (
                    <span className="inline-flex items-center gap-0.5 text-emerald-400">
                      <FileCheck2 className="h-3 w-3" /> Open Access
                    </span>
                  )}
                </div>
              </a>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
