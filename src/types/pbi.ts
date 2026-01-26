// PBI Combined Extraction Types - Resolution-level with embedded stages

export interface OperativeParagraph {
  number: number;
  action_verb: string;  // deprecated - use first word of summary
  summary: string;
}

export interface AffectedProgramme {
  section_number: string;
  section_name: string;
  programme_number: number | null;
  implementing_entity: string | null;
}

export interface CostByYear {
  year: string;
  amount: number;
}

export interface SectionCost {
  section_number: string;
  section_name: string;
  costs_by_year: CostByYear[];
}

export interface CostComponent {
  name: string;
  amount: number;
  year: string | null;
}

export interface PostRequirement {
  count: number;
  grade: string;
  title: string | null;
  post_type: string;
  section_number: string | null;
  duty_station: string | null;
}

export interface RecurrenceInfo {
  recurrence_type: string;
  start_year: number | null;
  end_year: number | null;
  has_sunset_clause: boolean;
  sunset_description: string | null;
}

export interface AbsorptionInfo {
  can_absorb: boolean;
  funding_mechanism: string;
  statement: string | null;
}

export interface StageExtraction {
  stage_type: string;
  document_symbol: string;
  total_cost: number | null;
  costs_by_section: SectionCost[];
  cost_components: CostComponent[];
  staff_assessment: number | null;
  posts: PostRequirement[];
  recommendation: string | null;
  decision: string | null;
  absorption: AbsorptionInfo | null;
}

export interface CostChange {
  from_stage: string;
  to_stage: string;
  amount_change: number;
  reason: string | null;
}

export interface PBIResolution {
  draft_resolution_symbol: string;
  final_resolution_symbol: string | null;
  title: string;
  session: number;
  originating_committee: string;
  substantive_agenda_item: string | null;
  budget_agenda_item: string | null;
  operative_paragraphs: OperativeParagraph[];
  mandate_summary: string;
  affected_programmes: AffectedProgramme[];
  recurrence: RecurrenceInfo | null;
  stages: StageExtraction[];
  cost_changes: CostChange[];
  final_approved_cost: number | null;
  final_approved_posts: number;
  extraction_confidence: string;
  extraction_notes: string | null;
  _source_documents: string[];
  _document_count: number;
  followup_reports: {
    symbol: string;
    title: string | null;
    date: string | null;
    thumbnail: string | null;
  }[];
}

export interface PBIExtractionData {
  extraction_version: number;
  schema: string;
  sessions: number[];
  total_resolutions: number;
  total_errors: number;
  results: PBIResolution[];
  errors: { draft_resolution: string; error: string }[];
}
