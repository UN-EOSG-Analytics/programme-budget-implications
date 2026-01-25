"use client";

import { useState, useEffect, useMemo, Fragment } from "react";
import { ChevronDown, ChevronRight, ExternalLink } from "lucide-react";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import type { PBIExtraction, PBIExtractionData } from "@/types/pbi";

type SortField = "resolution" | "amount";
type SortDirection = "asc" | "desc";

const formatAmount = (amount: number | null) =>
  amount ? `$${amount.toLocaleString()}` : "—";

const stageLabels: Record<string, string> = {
  main_committee_pbi: "SG → Main Committee",
  fifth_committee_pbi: "SG → Fifth Committee",
  acabq_report: "ACABQ Report",
  fifth_committee_report: "Fifth Committee Report",
  fifth_committee_decision: "Fifth Committee Decision",
  consolidated_statement: "Consolidated Statement",
  ecosoc_pbi: "ECOSOC PBI",
  other: "Other",
};

const stageOrder: Record<string, number> = {
  main_committee_pbi: 1,
  fifth_committee_pbi: 2,
  acabq_report: 3,
  fifth_committee_decision: 4,
  fifth_committee_report: 5,
  consolidated_statement: 10,
  other: 99,
};

const workflowStages = ["main_committee_pbi", "fifth_committee_pbi", "acabq_report", "fifth_committee_report"] as const;

interface ResolutionGroup {
  draft_resolution: string;
  title: string;
  stages: PBIExtraction[];
  final_amount: number | null;
  total_posts: number;
  year: number;
  finalStage: PBIExtraction | null;
}

interface YearGroup {
  year: number;
  resolutions: ResolutionGroup[];
  total: number;
}

function CircledNumber({ n, active = true, small = false }: { n: number; active?: boolean; small?: boolean }) {
  const size = small ? "h-4 w-4 text-[10px]" : "h-5 w-5 text-xs";
  return (
    <span
      className={`inline-flex items-center justify-center rounded-full font-medium ${size} ${
        active ? "bg-gray-700 text-white" : "bg-gray-200 text-gray-400"
      }`}
    >
      {n}
    </span>
  );
}

function groupByResolution(pbis: PBIExtraction[]): YearGroup[] {
  const byResolution = new Map<string, ResolutionGroup>();

  for (const pbi of pbis) {
    const key = pbi.draft_resolution_symbol || pbi.symbol;

    if (!byResolution.has(key)) {
      byResolution.set(key, {
        draft_resolution: key,
        title: pbi.draft_resolution_title || pbi.mandate_summary?.slice(0, 120) || "",
        stages: [],
        final_amount: null,
        total_posts: 0,
        year: pbi.year || 2024,
        finalStage: null,
      });
    }

    const group = byResolution.get(key)!;
    group.stages.push(pbi);

    const currentOrder = stageOrder[pbi.document_stage] || 99;
    const existingMaxOrder = group.stages
      .filter((s) => s.total_cost_current_year && s !== pbi)
      .map((s) => stageOrder[s.document_stage] || 99)
      .reduce((max, o) => Math.max(max, o), 0);
    if (pbi.total_cost_current_year && currentOrder >= existingMaxOrder) {
      group.final_amount = pbi.total_cost_current_year;
    }

    group.total_posts += pbi.posts.reduce((s, p) => s + p.count, 0);

    if (pbi.draft_resolution_title) {
      group.title = pbi.draft_resolution_title;
    }
  }

  for (const group of byResolution.values()) {
    group.stages.sort((a, b) => (stageOrder[a.document_stage] || 99) - (stageOrder[b.document_stage] || 99));
    // Find final stage: prefer fifth_committee_report, then acabq_report, then last available
    group.finalStage =
      group.stages.find((s) => s.document_stage === "fifth_committee_report") ||
      group.stages.find((s) => s.document_stage === "acabq_report") ||
      group.stages[group.stages.length - 1] ||
      null;
  }

  const byYear = new Map<number, YearGroup>();
  for (const resolution of byResolution.values()) {
    const year = resolution.year;
    if (!byYear.has(year)) {
      byYear.set(year, { year, resolutions: [], total: 0 });
    }
    const yearGroup = byYear.get(year)!;
    yearGroup.resolutions.push(resolution);
    yearGroup.total += resolution.final_amount || 0;
  }

  return [...byYear.values()]
    .sort((a, b) => b.year - a.year)
    .map((yg) => ({
      ...yg,
      resolutions: yg.resolutions.sort((a, b) => a.draft_resolution.localeCompare(b.draft_resolution)),
    }));
}

function StageBadges({ stages }: { stages: PBIExtraction[] }) {
  const present = new Set(stages.map((s) => s.document_stage));

  return (
    <div className="flex gap-1">
      {workflowStages.map((stage, idx) => (
        <CircledNumber key={stage} n={idx + 1} active={present.has(stage)} small />
      ))}
    </div>
  );
}

function FinalStageSummary({ pbi }: { pbi: PBIExtraction }) {
  const postCount = pbi.posts.reduce((s, p) => s + p.count, 0);
  const hasCostsBySection = pbi.costs_by_section.length > 0;
  const hasPosts = pbi.posts.length > 0;
  const years = hasCostsBySection ? pbi.costs_by_section[0]?.costs_by_year.map((c) => c.year) || [] : [];

  if (!hasCostsBySection && !hasPosts) return null;

  return (
    <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
      {hasCostsBySection && (
        <div className="rounded border bg-white p-3">
          <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">Costs by Section</div>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b text-gray-500">
                <th className="py-1 text-left">Section</th>
                {years.map((y) => (
                  <th key={y} className="py-1 text-right">{y}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pbi.costs_by_section.map((cs, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-1 font-mono">{cs.section_number}</td>
                  {cs.costs_by_year.map((cy) => (
                    <td key={cy.year} className="py-1 text-right">{cy.amount > 0 ? formatAmount(cy.amount) : "—"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {hasPosts && (
        <div className="rounded border bg-white p-3">
          <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">Staff Posts ({postCount})</div>
          <table className="w-full text-xs">
            <tbody>
              {pbi.posts.map((post, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-1 w-8">{post.count}×</td>
                  <td className="py-1 font-mono w-12">{post.grade || "—"}</td>
                  <td className="py-1 text-gray-600">{post.title || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function YearTable({
  group,
  sortField,
  sortDirection,
  onSort,
  expandedRows,
  toggleRow,
  onSelectStage,
  selectedSymbol,
}: {
  group: YearGroup;
  sortField: SortField;
  sortDirection: SortDirection;
  onSort: (field: SortField) => void;
  expandedRows: Set<string>;
  toggleRow: (key: string) => void;
  onSelectStage: (pbi: PBIExtraction) => void;
  selectedSymbol: string | null;
}) {
  const sortedResolutions = useMemo(() => {
    const sorted = [...group.resolutions];
    if (sortField === "resolution") {
      sorted.sort((a, b) => a.draft_resolution.localeCompare(b.draft_resolution));
    } else {
      sorted.sort((a, b) => (b.final_amount || 0) - (a.final_amount || 0));
    }
    if (sortDirection === "asc") sorted.reverse();
    return sorted;
  }, [group.resolutions, sortField, sortDirection]);

  const SortTh = ({ field, align, children }: { field: SortField; align?: "right"; children: React.ReactNode }) => (
    <th
      className={`cursor-pointer select-none px-4 py-2 text-xs font-medium uppercase tracking-wider text-gray-500 ${align === "right" ? "text-right" : "text-left"}`}
      onClick={() => onSort(field)}
    >
      {children}
      {sortField === field && <span className="ml-1">{sortDirection === "asc" ? "↑" : "↓"}</span>}
    </th>
  );

  return (
    <div className="overflow-hidden rounded-lg border bg-white">
      <div className="flex items-center justify-between border-b bg-gray-50 px-4 py-3">
        <span className="text-lg font-bold">{group.year}</span>
        <span className="text-sm text-gray-600">
          {formatAmount(group.total)} · {group.resolutions.length} resolutions
        </span>
      </div>
      <table className="w-full">
        <thead className="border-b bg-gray-50">
          <tr>
            <th className="w-8 px-4 py-2"></th>
            <SortTh field="resolution">Draft Resolution</SortTh>
            <th className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Stages</th>
            <th className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Title</th>
            <SortTh field="amount" align="right">Amount</SortTh>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200">
          {sortedResolutions.map((res) => {
            const isExpanded = expandedRows.has(res.draft_resolution);
            return (
              <Fragment key={res.draft_resolution}>
                <tr className="hover:bg-gray-50">
                  <td className="cursor-pointer px-4 py-3" onClick={() => toggleRow(res.draft_resolution)}>
                    {isExpanded ? <ChevronDown className="h-4 w-4 text-gray-400" /> : <ChevronRight className="h-4 w-4 text-gray-400" />}
                  </td>
                  <td className="cursor-pointer px-4 py-3" onClick={() => toggleRow(res.draft_resolution)}>
                    <a
                      href={`https://documents.un.org/doc/undoc/gen/${res.draft_resolution.replace(/\//g, "_")}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-sm text-un-blue hover:underline"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {res.draft_resolution}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </td>
                  <td className="cursor-pointer px-4 py-3" onClick={() => toggleRow(res.draft_resolution)}>
                    <StageBadges stages={res.stages} />
                  </td>
                  <td className="max-w-md cursor-pointer truncate px-4 py-3 text-sm text-gray-700" onClick={() => toggleRow(res.draft_resolution)}>
                    {res.title || "—"}
                  </td>
                  <td className="cursor-pointer px-4 py-3 text-right text-sm font-medium" onClick={() => toggleRow(res.draft_resolution)}>
                    {formatAmount(res.final_amount)}
                  </td>
                </tr>

                {isExpanded && (
                  <tr>
                    <td colSpan={5} className="bg-gray-100 px-4 py-4">
                      <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">Workflow Stages</div>
                      <div className="overflow-hidden rounded border bg-white">
                        <table className="w-full text-sm">
                          <tbody className="divide-y divide-gray-200">
                            {res.stages.map((stage, idx) => {
                              const isSelected = selectedSymbol === stage._source_symbol;
                              const postCount = stage.posts.reduce((s, p) => s + p.count, 0);
                              return (
                                <tr
                                  key={idx}
                                  className={`cursor-pointer ${isSelected ? "bg-blue-50" : "hover:bg-gray-50"}`}
                                  onClick={() => onSelectStage(stage)}
                                >
                                  <td className="w-8 px-3 py-2">
                                    <CircledNumber n={idx + 1} />
                                  </td>
                                  <td className="w-48 px-3 py-2 text-gray-600">{stageLabels[stage.document_stage] || stage.document_stage}</td>
                                  <td className="px-3 py-2">
                                    <a
                                      href={`https://documents.un.org/doc/undoc/gen/${stage.symbol.replace(/\//g, "_")}`}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="inline-flex items-center gap-1 font-mono text-xs text-un-blue hover:underline"
                                      onClick={(e) => e.stopPropagation()}
                                    >
                                      {stage.symbol}
                                      <ExternalLink className="h-3 w-3" />
                                    </a>
                                  </td>
                                  <td className="px-3 py-2 text-xs text-gray-500">{postCount > 0 && `${postCount} posts`}</td>
                                  <td className="px-3 py-2 text-right font-medium">{formatAmount(stage.total_cost_current_year)}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>

                      {res.finalStage && <FinalStageSummary pbi={res.finalStage} />}
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function DetailContent({ pbi }: { pbi: PBIExtraction }) {
  const postCount = pbi.posts.reduce((s, p) => s + p.count, 0);

  return (
    <div className="space-y-5 p-4">
      {pbi.total_cost_current_year && (
        <div className="rounded border bg-gray-50 p-4">
          <p className="text-xs text-gray-500">Total Cost</p>
          <p className="text-2xl font-bold">{formatAmount(pbi.total_cost_current_year)}</p>
          {pbi.total_cost_all_years && pbi.total_cost_all_years !== pbi.total_cost_current_year && (
            <p className="text-sm text-gray-600">All years: {formatAmount(pbi.total_cost_all_years)}</p>
          )}
        </div>
      )}

      <div>
        {pbi.draft_resolution_title && <h3 className="mb-1 font-medium">{pbi.draft_resolution_title}</h3>}
        <p className="text-sm text-gray-600">{pbi.mandate_summary}</p>
      </div>

      {pbi.operative_paragraphs.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Operative Paragraphs</h4>
          {pbi.operative_paragraphs.map((op, i) => (
            <p key={i} className="mb-1 text-sm text-gray-600">
              <span className="font-medium">§{op.number}</span> {op.action_verb}: {op.summary}
            </p>
          ))}
        </div>
      )}

      {pbi.affected_programmes.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Budget Sections</h4>
          {pbi.affected_programmes.map((ap, i) => (
            <p key={i} className="text-sm text-gray-600">
              §{ap.section_number} {ap.section_name}
            </p>
          ))}
        </div>
      )}

      {pbi.costs_by_section.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Costs by Section</h4>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-gray-500">
                <th className="py-1">Section</th>
                {pbi.costs_by_section[0]?.costs_by_year.map((cy) => (
                  <th key={cy.year} className="py-1 text-right">{cy.year}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pbi.costs_by_section.map((cs, i) => (
                <tr key={i} className="border-b">
                  <td className="py-1 font-mono text-xs">{cs.section_number}</td>
                  {cs.costs_by_year.map((cy) => (
                    <td key={cy.year} className="py-1 text-right text-xs">{cy.amount > 0 ? formatAmount(cy.amount) : "—"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pbi.posts.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Staff Posts ({postCount})</h4>
          <table className="w-full text-sm">
            <tbody>
              {pbi.posts.map((post, i) => (
                <tr key={i} className="border-b">
                  <td className="py-1">{post.count}×</td>
                  <td className="py-1 font-mono">{post.grade || "—"}</td>
                  <td className="py-1">{post.title || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pbi.recurrence && (
        <div>
          <h4 className="mb-1 text-sm font-semibold">Recurrence</h4>
          <p className="text-sm text-gray-600">
            {pbi.recurrence.recurrence_type.replace(/_/g, " ")}
            {pbi.recurrence.start_year && ` (${pbi.recurrence.start_year}${pbi.recurrence.end_year ? `–${pbi.recurrence.end_year}` : "+"})`}
          </p>
        </div>
      )}

      {pbi.absorption && (
        <div>
          <h4 className="mb-1 text-sm font-semibold">Funding</h4>
          <p className="text-sm text-gray-600">
            {pbi.absorption.can_absorb ? "Can absorb" : "Cannot absorb"} — {pbi.absorption.funding_mechanism.replace(/_/g, " ")}
          </p>
        </div>
      )}

      {pbi.extraction_notes && (
        <div className="rounded bg-gray-50 p-3 text-xs text-gray-500">{pbi.extraction_notes}</div>
      )}
    </div>
  );
}

export default function PBIPage() {
  const [data, setData] = useState<PBIExtraction[]>([]);
  const [loading, setLoading] = useState(true);
  const [sortField, setSortField] = useState<SortField>("resolution");
  const [sortDirection, setSortDirection] = useState<SortDirection>("asc");
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [selectedPBI, setSelectedPBI] = useState<PBIExtraction | null>(null);

  useEffect(() => {
    fetch("/data/pbi_extractions.json")
      .then((res) => res.json())
      .then((json: PBIExtractionData) => {
        setData(json.results);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to load PBI data:", err);
        setLoading(false);
      });
  }, []);

  const handleSort = (field: SortField) => {
    if (field === sortField) {
      setSortDirection((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortField(field);
      setSortDirection(field === "resolution" ? "asc" : "desc");
    }
  };

  const toggleRow = (key: string) => {
    setExpandedRows((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const yearGroups = useMemo(() => groupByResolution(data), [data]);
  const totalCost = yearGroups.reduce((sum, yg) => sum + yg.total, 0);
  const totalResolutions = yearGroups.reduce((sum, yg) => sum + yg.resolutions.length, 0);

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col">
        <Header />
        <main className="flex flex-1 items-center justify-center">
          <div className="text-gray-600">Loading...</div>
        </main>
        <Footer />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <main className="flex-1 bg-gray-100 p-6">
        <div className="mx-auto max-w-6xl space-y-6">
          <div>
            <h1 className="text-2xl font-bold">Programme Budget Implications</h1>
            <p className="text-sm text-gray-500">
              {totalResolutions} resolutions · {data.length} documents · {formatAmount(totalCost)} total
            </p>
          </div>

          <div className="space-y-6">
            {yearGroups.map((group) => (
              <YearTable
                key={group.year}
                group={group}
                sortField={sortField}
                sortDirection={sortDirection}
                onSort={handleSort}
                expandedRows={expandedRows}
                toggleRow={toggleRow}
                onSelectStage={setSelectedPBI}
                selectedSymbol={selectedPBI?._source_symbol || null}
              />
            ))}
          </div>
        </div>
      </main>
      <Footer />

      <Sheet open={!!selectedPBI} onOpenChange={(open) => !open && setSelectedPBI(null)}>
        <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-lg">
          {selectedPBI && (
            <>
              <SheetHeader className="px-4 pt-4">
                <SheetTitle className="font-mono">{selectedPBI.symbol}</SheetTitle>
                <SheetDescription>{stageLabels[selectedPBI.document_stage]}</SheetDescription>
              </SheetHeader>
              <DetailContent pbi={selectedPBI} />
            </>
          )}
        </SheetContent>
      </Sheet>
    </div>
  );
}
