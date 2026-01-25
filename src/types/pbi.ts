export interface OperativeParagraph {
  number: number;
  action_verb: string;
  summary: string;
}

export interface AffectedProgramme {
  programme_number: number | null;
  programme_name: string | null;
  section_number: string;
  section_name: string;
  implementing_entity: string | null;
}

export interface CostByYear {
  year: string;
  amount: number;
}

export interface CostBySection {
  section_number: string;
  section_name: string;
  costs_by_year: CostByYear[];
  total: number | null;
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
  effective_date: string | null;
  end_date: string | null;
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
  absorption_statement: string | null;
}

export interface PBIExtraction {
  symbol: string;
  session: number | null;
  year: number | null;
  document_stage: string;
  originating_committee: string | null;
  draft_resolution_symbol: string | null;
  draft_resolution_title: string | null;
  substantive_agenda_item_number: string | null;
  substantive_agenda_item_title: string | null;
  budget_agenda_item_number: string | null;
  operative_paragraphs: OperativeParagraph[];
  mandate_summary: string;
  affected_programmes: AffectedProgramme[];
  total_cost_current_year: number | null;
  total_cost_all_years: number | null;
  costs_by_section: CostBySection[];
  cost_components: CostComponent[];
  staff_assessment_amount: number | null;
  posts: PostRequirement[];
  recurrence: RecurrenceInfo | null;
  absorption: AbsorptionInfo | null;
  extraction_confidence: string;
  extraction_notes: string | null;
  _source_symbol: string;
  _original_metadata?: {
    proper_title: string | null;
    agenda_item_number: string[] | null;
    agenda_item_title: string[] | null;
  };
}

export interface PBIExtractionData {
  extraction_version: number;
  total_processed: number;
  successful: number;
  errors: number;
  results: PBIExtraction[];
}
