"use client";

import { useState, useEffect, useMemo } from "react";
import { ExternalLink, FileText, Sparkles } from "lucide-react";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import type { PBIResolution, PBIExtractionData, StageExtraction } from "@/types/pbi";

function AiText({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <span className={`inline ${className}`}>
      {children}
      <Tooltip>
        <TooltipTrigger asChild>
          <Sparkles className="ml-1 inline h-3 w-3 text-gray-300 hover:text-gray-400" />
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-xs text-xs">
          AI-generated summary based on document content
        </TooltipContent>
      </Tooltip>
    </span>
  );
}

type SortField = "resolution" | "amount";
type SortDirection = "asc" | "desc";

const formatAmount = (amount: number | null) =>
  amount ? `$${amount.toLocaleString()}` : "—";

const stageLabels: Record<string, string> = {
  main_committee_pbi: "SG → Main Committee",
  fifth_committee_pbi: "SG → Fifth Committee",
  acabq_report: "ACABQ Report",
  fifth_committee_report: "Fifth Committee Report",
};

const stageOrder: Record<string, number> = {
  main_committee_pbi: 1,
  fifth_committee_pbi: 2,
  acabq_report: 3,
  fifth_committee_report: 4,
};

const workflowStages = ["main_committee_pbi", "fifth_committee_pbi", "acabq_report", "fifth_committee_report"] as const;

function CircledNumber({ n, active = true, small = false }: { n: number; active?: boolean; small?: boolean }) {
  const size = small ? "h-4 w-4 text-[10px]" : "h-5 w-5 text-xs";
  return (
    <span className={`inline-flex items-center justify-center rounded-full font-medium ${size} ${active ? "bg-gray-700 text-white" : "bg-gray-200 text-gray-400"}`}>
      {n}
    </span>
  );
}

function StageBadges({ stages }: { stages: StageExtraction[] }) {
  const present = new Set(stages.map((s) => s.stage_type));
  return (
    <div className="flex gap-1">
      {workflowStages.map((stage, idx) => (
        <CircledNumber key={stage} n={idx + 1} active={present.has(stage)} small />
      ))}
    </div>
  );
}

function SectionBadges({ sections }: { sections: { section_number: string }[] }) {
  const unique = [...new Set(sections.map((s) => s.section_number))].sort((a, b) => {
    const numA = parseInt(a) || 999;
    const numB = parseInt(b) || 999;
    return numA - numB;
  });
  return (
    <div className="relative max-w-24">
      <div className="flex gap-1 overflow-x-auto scrollbar-none">
        {unique.map((s) => (
          <span key={s} className="shrink-0 rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[10px] text-gray-600">
            {s}
          </span>
        ))}
      </div>
      <div className="pointer-events-none absolute right-0 top-0 h-full w-4 bg-gradient-to-l from-white to-transparent" />
    </div>
  );
}

function getYear(session: number): number {
  return session + 1945;
}

interface YearGroup {
  year: number;
  resolutions: PBIResolution[];
  total: number;
}

function groupByYear(resolutions: PBIResolution[]): YearGroup[] {
  const byYear = new Map<number, YearGroup>();
  
  for (const res of resolutions) {
    const year = getYear(res.session);
    if (!byYear.has(year)) {
      byYear.set(year, { year, resolutions: [], total: 0 });
    }
    const group = byYear.get(year)!;
    group.resolutions.push(res);
    group.total += res.final_approved_cost || 0;
  }
  
  return [...byYear.values()]
    .sort((a, b) => b.year - a.year)
    .map((yg) => ({
      ...yg,
      resolutions: yg.resolutions.sort((a, b) => a.draft_resolution_symbol.localeCompare(b.draft_resolution_symbol)),
    }));
}

function YearTable({
  group,
  sortField,
  sortDirection,
  onSort,
  onSelectResolution,
  selectedSymbol,
}: {
  group: YearGroup;
  sortField: SortField;
  sortDirection: SortDirection;
  onSort: (field: SortField) => void;
  onSelectResolution: (res: PBIResolution) => void;
  selectedSymbol: string | null;
}) {
  const sortedResolutions = useMemo(() => {
    const sorted = [...group.resolutions];
    if (sortField === "resolution") {
      sorted.sort((a, b) => a.draft_resolution_symbol.localeCompare(b.draft_resolution_symbol));
    } else {
      sorted.sort((a, b) => (b.final_approved_cost || 0) - (a.final_approved_cost || 0));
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
      <div className="overflow-x-auto">
      <table className="w-full min-w-[700px]">
        <thead className="border-b bg-gray-50">
          <tr>
            <SortTh field="resolution">Resolution</SortTh>
            <th className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Stages</th>
            <th className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Sections</th>
            <th className="px-4 py-2 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Title</th>
            <SortTh field="amount" align="right">Final Amount</SortTh>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200">
          {sortedResolutions.map((res) => {
            const isSelected = selectedSymbol === res.draft_resolution_symbol;
            const displaySymbol = res.final_resolution_symbol || res.draft_resolution_symbol;
            return (
              <tr
                key={res.draft_resolution_symbol}
                className={`cursor-pointer ${isSelected ? "bg-blue-50" : "hover:bg-gray-50"}`}
                onClick={() => onSelectResolution(res)}
              >
                <td className="whitespace-nowrap px-4 py-3">
                  <span className={`font-mono text-xs ${res.final_resolution_symbol ? "text-gray-900" : "text-gray-400"}`}>{displaySymbol}</span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <StageBadges stages={res.stages} />
                    {res.followup_reports?.length > 0 && <FileText className="h-4 w-4 text-gray-400" />}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <SectionBadges sections={res.affected_programmes} />
                </td>
                <td className="max-w-xs truncate px-4 py-3 text-sm text-gray-700">
                  {res.title || "—"}
                </td>
                <td className="px-4 py-3 text-right text-sm font-medium">
                  {formatAmount(res.final_approved_cost)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
    </div>
  );
}

function DetailContent({ resolution }: { resolution: PBIResolution }) {
  const sortedStages = [...resolution.stages].sort((a, b) => (stageOrder[a.stage_type] || 99) - (stageOrder[b.stage_type] || 99));
  
  return (
    <div className="space-y-5 p-4">
      {/* Resolution Links */}
      <div className="space-y-1 text-sm">
        {resolution.final_resolution_symbol ? (
          <>
            <div className="flex items-center gap-2">
              <span className="w-10 text-xs text-gray-400">Final</span>
              <a href={`https://undocs.org/en/${resolution.final_resolution_symbol}`} target="_blank" rel="noopener noreferrer" className="font-mono text-un-blue hover:underline">
                {resolution.final_resolution_symbol}
              </a>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-10 text-xs text-gray-400">Draft</span>
              <a href={`https://undocs.org/en/${resolution.draft_resolution_symbol}`} target="_blank" rel="noopener noreferrer" className="font-mono text-gray-500 hover:underline">
                {resolution.draft_resolution_symbol}
              </a>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2">
            <span className="w-10 text-xs text-gray-400">Draft</span>
            <a href={`https://undocs.org/en/${resolution.draft_resolution_symbol}`} target="_blank" rel="noopener noreferrer" className="font-mono text-un-blue hover:underline">
              {resolution.draft_resolution_symbol}
            </a>
          </div>
        )}
      </div>

      {/* Title & Summary */}
      <div>
        <h3 className="mb-1 font-medium">{resolution.title}</h3>
        <p className="text-sm text-gray-600">
          <AiText>{resolution.mandate_summary}</AiText>
        </p>
      </div>

      {/* Operative Paragraphs */}
      {resolution.operative_paragraphs.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Operative Paragraphs</h4>
          {resolution.operative_paragraphs.map((op, i) => {
            const [firstWord, ...rest] = op.summary.split(" ");
            return (
              <p key={i} className="mb-1 text-sm text-gray-600">
                <span className="font-medium">§{op.number}</span>{" "}
                <span className="font-medium">{firstWord}</span> {rest.join(" ")}
              </p>
            );
          })}
        </div>
      )}

      {/* Follow-up Reports */}
      {resolution.followup_reports?.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">SG Reports Pursuant to Resolution</h4>
          <div className="space-y-2">
            {resolution.followup_reports.map((rep, i) => (
              <a
                key={i}
                href={`https://undocs.org/en/${rep.symbol}`}
                target="_blank"
                rel="noopener noreferrer"
                className="flex gap-3 rounded border p-2 hover:bg-gray-50"
              >
                {rep.thumbnail && (
                  <img src={rep.thumbnail} alt="" className="h-24 w-auto shrink-0 rounded border bg-gray-100" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-sm text-un-blue">{rep.symbol}</div>
                  {rep.date && <div className="text-xs text-gray-400">{rep.date}</div>}
                  {rep.title && <p className="mt-1 text-sm text-gray-600 line-clamp-3">{rep.title}</p>}
                </div>
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Budget Sections */}
      {resolution.affected_programmes.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Budget Sections</h4>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-gray-500">
                <th className="py-1 w-16">Section</th>
                <th className="py-1">Name</th>
                <th className="py-1">Entity</th>
              </tr>
            </thead>
            <tbody>
              {resolution.affected_programmes.map((ap, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-1 font-mono">{ap.section_number}</td>
                  <td className="py-1 text-gray-700">{ap.section_name}</td>
                  <td className="py-1 text-gray-500">{ap.implementing_entity || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Money Summary */}
      <div className="rounded border bg-gray-50 p-3">
        <div className="flex items-baseline justify-between">
          <span className="text-sm text-gray-500">Final Approved</span>
          <span className="text-xl font-bold">{formatAmount(resolution.final_approved_cost)}</span>
        </div>
        {resolution.final_approved_posts > 0 && (
          <p className="text-right text-sm text-gray-600">{resolution.final_approved_posts} posts</p>
        )}
      </div>

      {/* Workflow Stages */}
      <div>
        <h4 className="mb-2 text-sm font-semibold">Workflow Stages</h4>
        <div className="space-y-3">
          {sortedStages.map((stage, idx) => {
            const postCount = stage.posts.reduce((s, p) => s + p.count, 0);
            const years = stage.costs_by_section.length > 0
              ? [...new Set(stage.costs_by_section.flatMap(cs => cs.costs_by_year.map(c => c.year)))].sort()
              : [];
            
            return (
              <div key={idx} className="rounded border bg-white">
                <div className="flex items-center justify-between border-b bg-gray-50 px-3 py-2">
                  <div className="flex items-center gap-2">
                    <CircledNumber n={idx + 1} />
                    <span className="text-sm font-medium">{stageLabels[stage.stage_type]}</span>
                  </div>
                  <a
                    href={`https://undocs.org/en/${stage.document_symbol}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-mono text-xs text-un-blue hover:underline"
                  >
                    {stage.document_symbol}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
                
                <div className="p-3 text-sm">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-gray-500">Total</span>
                    <span className="font-medium">{formatAmount(stage.total_cost)}</span>
                  </div>
                  
                  {stage.costs_by_section.length > 0 && (
                    <div className="mb-3">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="border-b text-gray-500">
                            <th className="py-1 text-left">Section</th>
                            {years.map(y => <th key={y} className="py-1 text-right">{y}</th>)}
                          </tr>
                        </thead>
                        <tbody>
                          {stage.costs_by_section.map((cs, i) => (
                            <tr key={i} className="border-b last:border-0">
                              <td className="py-1 font-mono">{cs.section_number}</td>
                              {years.map(y => {
                                const cost = cs.costs_by_year.find(c => c.year === y);
                                return <td key={y} className="py-1 text-right">{cost && cost.amount > 0 ? formatAmount(cost.amount) : "—"}</td>;
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  
                  {postCount > 0 && (
                    <div className="text-xs">
                      <span className="text-gray-500">Posts: </span>
                      {stage.posts.map((p, i) => (
                        <span key={i} className="mr-2">{p.count}× {p.grade || "ungraded"}</span>
                      ))}
                    </div>
                  )}
                  
                  {stage.recommendation && (
                    <p className="mt-2 text-xs text-gray-600"><span className="font-medium">Recommendation:</span> <AiText>{stage.recommendation}</AiText></p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Cost Changes */}
      {resolution.cost_changes.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Cost Evolution</h4>
          {resolution.cost_changes.map((cc, i) => (
            <div key={i} className="mb-2 rounded bg-gray-50 p-2 text-sm">
              <div className="flex items-center gap-2">
                <span className={cc.amount_change < 0 ? "font-medium text-green-600" : "font-medium text-red-600"}>
                  {cc.amount_change < 0 ? "−" : "+"}{formatAmount(Math.abs(cc.amount_change))}
                </span>
                <span className="text-gray-500">{stageLabels[cc.from_stage]?.split("→")[0]} → {stageLabels[cc.to_stage]?.split("→")[0]}</span>
              </div>
              {cc.reason && <p className="mt-1 text-xs text-gray-500"><AiText>{cc.reason}</AiText></p>}
            </div>
          ))}
        </div>
      )}

      {/* Recurrence */}
      {resolution.recurrence && (
        <div>
          <h4 className="mb-1 text-sm font-semibold">Cost Type</h4>
          <p className="text-sm text-gray-600">
            {resolution.recurrence.recurrence_type === "one_time" ? "Non-recurrent" :
             resolution.recurrence.recurrence_type === "annual_open_ended" ? "Recurrent (ongoing)" :
             resolution.recurrence.recurrence_type === "annual_fixed_period" ? "Recurrent (fixed period)" :
             resolution.recurrence.recurrence_type.replace(/_/g, " ")}
            {resolution.recurrence.start_year && resolution.recurrence.end_year && resolution.recurrence.start_year !== resolution.recurrence.end_year
              ? ` — ${resolution.recurrence.start_year}–${resolution.recurrence.end_year}`
              : resolution.recurrence.start_year && !resolution.recurrence.end_year
              ? ` — from ${resolution.recurrence.start_year}`
              : ""}
          </p>
        </div>
      )}

    </div>
  );
}

export default function PBIPage() {
  const [data, setData] = useState<PBIResolution[]>([]);
  const [loading, setLoading] = useState(true);
  const [sortField, setSortField] = useState<SortField>("resolution");
  const [sortDirection, setSortDirection] = useState<SortDirection>("asc");
  const [selectedResolution, setSelectedResolution] = useState<PBIResolution | null>(null);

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

  const yearGroups = useMemo(() => groupByYear(data), [data]);
  const totalCost = yearGroups.reduce((sum, yg) => sum + yg.total, 0);
  const totalPosts = data.reduce((sum, r) => sum + r.final_approved_posts, 0);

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
    <TooltipProvider>
      <div className="flex min-h-screen flex-col">
        <Header />
        <main className="flex-1 bg-gray-100 p-6">
          <div className="mx-auto max-w-6xl space-y-6">
            <div className="space-y-6">
              {yearGroups.map((group) => (
                <YearTable
                  key={group.year}
                  group={group}
                  sortField={sortField}
                  sortDirection={sortDirection}
                  onSort={handleSort}
                  onSelectResolution={setSelectedResolution}
                  selectedSymbol={selectedResolution?.draft_resolution_symbol || null}
                />
              ))}
            </div>
          </div>
        </main>
        <Footer />

        <Sheet open={!!selectedResolution} onOpenChange={(open) => !open && setSelectedResolution(null)}>
          <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-xl">
            {selectedResolution && (
              <>
                <SheetHeader className="px-4 pt-4">
                  <SheetTitle className="font-mono">{selectedResolution.draft_resolution_symbol}</SheetTitle>
                  <SheetDescription>{selectedResolution.originating_committee} Committee · Session {selectedResolution.session}</SheetDescription>
              </SheetHeader>
              <DetailContent resolution={selectedResolution} />
            </>
          )}
        </SheetContent>
      </Sheet>
      </div>
    </TooltipProvider>
  );
}
