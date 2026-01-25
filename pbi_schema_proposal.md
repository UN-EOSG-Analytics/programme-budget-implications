# Comprehensive PBI Data Schema Proposal

Based on detailed reading of actual PBI documents, this schema captures all extractable structured data.

## Key Insights from Document Analysis

### 1. Document Lifecycle & Relationships
- **Main Committee PBI** (A/C.X/YY/L.ZZ) → **Fifth Committee version** (A/C.5/YY/ZZ) → **ACABQ Report** (A/YY/7/Add.ZZ) → **Fifth Committee Decision** (bundled in A/C.5/YY/L.ZZ)
- The *same* SG statement is resubmitted to Fifth Committee with new intro paragraph
- Fifth Committee bundles multiple PBIs into a single draft decision document
- ACABQ reviews and may recommend different treatment (absorb vs. charge to contingency fund)

### 2. Operative Paragraph Citations
- Each PBI explicitly cites operative paragraphs from the draft resolution
- Format: "Under the terms of operative paragraphs 2, 3, 6, 12 and 13 of draft resolution A/C.1/79/L.39, the General Assembly would..."
- The paragraphs contain the specific mandate language

### 3. Budget Section/Entity Attribution
- **Programme** = substantive work area (Programme 3, Disarmament)
- **Section** = budget line (Section 4, Disarmament)
- **Implementing Entity** = Department/Office that executes (Office for Disarmament Affairs)
- These are explicitly mapped: "Programme 3, Disarmament (A/79/6 (Sect. 4))"

### 4. Cost Components
Two categories with distinct line items:
- **Conference-servicing**: Documentation, Interpretation, Webcasting
- **Non-conference-servicing**: Posts, Other staff costs, Consultants, Experts, Travel, Contractual services, General operating expenses, Furniture & equipment, Grants & contributions

### 5. Temporal Patterns
- **Single year**: Just current budget year
- **Multi-year finite**: 2025, 2026, 2027, 2028 (e.g., working group with end date)
- **Open-ended recurring**: "2029 and thereafter" or "biennially thereafter"
- Posts may have specific effective dates: "effective 1 January 2025" or "effective 1 January 2027"

---

## Proposed Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "PBI_Document",
  "type": "object",
  "properties": {
    
    "document_identity": {
      "type": "object",
      "properties": {
        "symbol": { "type": "string", "description": "UN document symbol (e.g., A/C.1/79/L.84)" },
        "session": { "type": "integer", "description": "GA session number" },
        "date": { "type": "string", "format": "date" },
        "distribution": { "type": "string", "enum": ["Limited", "General"] },
        "language": { "type": "string" }
      }
    },
    
    "document_stage": {
      "type": "object",
      "properties": {
        "stage": {
          "type": "string",
          "enum": [
            "main_committee_pbi",
            "fifth_committee_pbi",
            "acabq_report",
            "fifth_committee_decision",
            "consolidated_statement"
          ]
        },
        "originating_committee": {
          "type": "string",
          "enum": ["First", "Second", "Third", "Fourth", "Sixth", "Plenary", "ECOSOC"]
        },
        "issuer": {
          "type": "string",
          "enum": ["Secretary-General", "Fifth Committee", "ACABQ", "Fifth Committee Chair"]
        }
      }
    },
    
    "related_documents": {
      "type": "object",
      "properties": {
        "draft_resolution": {
          "type": "object",
          "properties": {
            "symbol": { "type": "string", "description": "e.g., A/C.1/79/L.39" },
            "title": { "type": "string" }
          }
        },
        "main_committee_pbi": { "type": "string", "description": "Symbol of original SG statement" },
        "fifth_committee_pbi": { "type": "string" },
        "acabq_report": { "type": "string" },
        "fifth_committee_decision": { "type": "string" },
        "source_documents": {
          "type": "array",
          "items": { "type": "string" },
          "description": "Referenced documents (A/78/986, A/79/196, etc.)"
        }
      }
    },
    
    "agenda_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "number": { "type": "string" },
          "title": { "type": "string" },
          "type": { "type": "string", "enum": ["substantive", "budget"] }
        }
      },
      "description": "Substantive item listed first in Main Committee, Budget item first in Fifth Committee"
    },
    
    "mandate": {
      "type": "object",
      "properties": {
        "operative_paragraphs": {
          "type": "array",
          "items": { "type": "integer" },
          "description": "e.g., [2, 3, 6, 12, 13]"
        },
        "mandate_summary": {
          "type": "string",
          "description": "Plain language summary of what GA would do"
        },
        "mandate_details": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "paragraph": { "type": "integer" },
              "action_verb": { "type": "string", "enum": ["Decide", "Request", "Also decide", "Further decide", "Call upon"] },
              "action_description": { "type": "string" }
            }
          }
        }
      }
    },
    
    "affected_programmes": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "programme_number": { "type": "integer", "description": "e.g., 3" },
          "programme_name": { "type": "string", "description": "e.g., Disarmament" },
          "budget_section_number": { "type": "string", "description": "e.g., 4 or 29C" },
          "budget_section_name": { "type": "string", "description": "e.g., Disarmament" },
          "fascicle_reference": { "type": "string", "description": "e.g., A/79/6 (Sect. 4)" },
          "implementing_entity": {
            "type": "string",
            "description": "e.g., Office for Disarmament Affairs"
          }
        }
      }
    },
    
    "deliverables": {
      "type": "object",
      "properties": {
        "meetings": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": { "type": "string", "description": "e.g., consultations, session, conference" },
              "days": { "type": "integer" },
              "meetings_count": { "type": "integer" },
              "location": { "type": "string" },
              "year": { "type": "integer" },
              "interpretation_languages": { "type": "integer" }
            }
          }
        },
        "documentation": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "type": { "type": "string", "description": "pre-session, in-session, report" },
              "word_count": { "type": "integer" },
              "languages": { "type": "integer", "default": 6 },
              "year": { "type": "integer" }
            }
          }
        },
        "other_activities": {
          "type": "array",
          "items": { "type": "string" }
        }
      }
    },
    
    "costs": {
      "type": "object",
      "properties": {
        "currency": { "type": "string", "default": "USD" },
        "recosting_status": { "type": "string", "enum": ["before_recosting", "after_recosting"] },
        
        "by_year": {
          "type": "object",
          "additionalProperties": {
            "type": "object",
            "properties": {
              "total": { "type": "number" },
              "conference_servicing": { "type": "number" },
              "non_conference_servicing": { "type": "number" }
            }
          },
          "description": "Keys are years: '2025', '2026', '2029_and_thereafter', etc."
        },
        
        "by_section": {
          "type": "object",
          "additionalProperties": {
            "type": "object",
            "properties": {
              "section_name": { "type": "string" },
              "by_year": {
                "type": "object",
                "additionalProperties": { "type": "number" }
              },
              "by_component": {
                "type": "object",
                "properties": {
                  "documentation": { "type": "number" },
                  "interpretation": { "type": "number" },
                  "other_staff_costs": { "type": "number" },
                  "webcasting": { "type": "number" },
                  "videoconference": { "type": "number" },
                  "posts": { "type": "number" },
                  "consultants": { "type": "number" },
                  "experts": { "type": "number" },
                  "travel_representatives": { "type": "number" },
                  "travel_staff": { "type": "number" },
                  "contractual_services": { "type": "number" },
                  "general_operating_expenses": { "type": "number" },
                  "furniture_equipment": { "type": "number" },
                  "grants_contributions": { "type": "number" }
                }
              }
            }
          },
          "description": "Keys are section numbers: '2', '4', '16', '28', '29C', '36', etc."
        },
        
        "staff_assessment": {
          "type": "object",
          "properties": {
            "section_36_amount": { "type": "number" },
            "offset_income_section_1": { "type": "number" }
          },
          "description": "Staff assessment is always offset by income"
        },
        
        "summary": {
          "type": "object",
          "properties": {
            "total_2025": { "type": "number" },
            "total_excluding_staff_assessment": { "type": "number" },
            "total_including_staff_assessment": { "type": "number" },
            "contingency_fund_charge": { "type": "number" }
          }
        }
      }
    },
    
    "posts": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "count": { "type": "integer" },
          "grade": { "type": "string", "description": "D-1, P-5, P-4, P-3, P-2, GS(OL), GS(PL)" },
          "title": { "type": "string", "description": "Functional title" },
          "type": { 
            "type": "string", 
            "enum": ["established", "temporary", "general_temporary_assistance"] 
          },
          "budget_section": { "type": "string" },
          "duty_station": { "type": "string", "description": "Vienna, New York, Geneva, Nairobi" },
          "effective_date": { "type": "string", "format": "date", "description": "e.g., 2025-01-01" },
          "end_date": { "type": "string", "format": "date", "description": "null if permanent/open-ended" },
          "justification": { "type": "string" },
          "annual_cost": { "type": "number" }
        }
      }
    },
    
    "recurrence": {
      "type": "object",
      "properties": {
        "type": {
          "type": "string",
          "enum": [
            "one_time",
            "annual_fixed_period",
            "annual_open_ended",
            "biennial",
            "per_conference_cycle"
          ]
        },
        "start_year": { "type": "integer" },
        "end_year": { "type": "integer", "description": "null if open-ended" },
        "sunset_clause": { "type": "boolean" },
        "sunset_description": { "type": "string" },
        "renewal_mechanism": {
          "type": "string",
          "description": "e.g., 'mandate reviewed annually', 'conference decides'"
        },
        "future_years_treatment": {
          "type": "string",
          "description": "e.g., 'reflected under respective years proposed programme budget'"
        }
      }
    },
    
    "absorption": {
      "type": "object",
      "properties": {
        "can_absorb": { "type": "boolean" },
        "absorption_statement": { "type": "string" },
        "activities_terminable": { "type": "boolean" },
        "funding_mechanism": {
          "type": "string",
          "enum": [
            "contingency_fund",
            "additional_appropriation",
            "absorption_within_existing",
            "financial_performance_report",
            "revised_estimates"
          ]
        }
      }
    },
    
    "acabq_review": {
      "type": "object",
      "description": "Only present for ACABQ reports or if ACABQ recommendation differs",
      "properties": {
        "report_symbol": { "type": "string" },
        "recommendation": {
          "type": "string",
          "enum": ["approve_as_requested", "approve_modified", "absorb", "reject"]
        },
        "recommended_amount": { "type": "number" },
        "comments": { "type": "string" }
      }
    },
    
    "fifth_committee_decision": {
      "type": "object",
      "description": "Final decision outcome",
      "properties": {
        "decision_symbol": { "type": "string" },
        "outcome": {
          "type": "string",
          "enum": [
            "charge_contingency_fund",
            "absorb_if_possible",
            "report_in_performance",
            "additional_appropriation"
          ]
        },
        "final_amount": { "type": "number" },
        "posts_approved": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "count": { "type": "integer" },
              "grades": { "type": "string" },
              "section": { "type": "string" },
              "effective_from": { "type": "string" },
              "effective_until": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

---

## Example: Populated Schema for A/C.1/79/L.84

```json
{
  "document_identity": {
    "symbol": "A/C.1/79/L.84",
    "session": 79,
    "date": "2024-11-01",
    "distribution": "Limited",
    "language": "English"
  },
  
  "document_stage": {
    "stage": "main_committee_pbi",
    "originating_committee": "First",
    "issuer": "Secretary-General"
  },
  
  "related_documents": {
    "draft_resolution": {
      "symbol": "A/C.1/79/L.39",
      "title": "Nuclear war effects and scientific research"
    },
    "main_committee_pbi": null,
    "fifth_committee_pbi": "A/C.5/79/16",
    "acabq_report": "A/79/7/Add.31",
    "fifth_committee_decision": "A/C.5/79/L.22"
  },
  
  "agenda_items": [
    { "number": "98", "title": "General and complete disarmament", "type": "substantive" },
    { "number": "139", "title": "Proposed programme budget for 2025", "type": "budget" }
  ],
  
  "mandate": {
    "operative_paragraphs": [2, 3, 6, 12, 13],
    "mandate_summary": "Establish independent Scientific Panel on Effects of Nuclear War (21 members) to examine physical effects and societal consequences, hold consultations 2025-2026, submit report to GA 82nd session in 2027",
    "mandate_details": [
      {
        "paragraph": 2,
        "action_verb": "Decide",
        "action_description": "establish an independent Scientific Panel on the Effects of Nuclear War, consisting of 21 members"
      },
      {
        "paragraph": 3,
        "action_verb": "Also decide",
        "action_description": "Panel should examine physical effects and societal consequences of nuclear war"
      },
      {
        "paragraph": 6,
        "action_verb": "Call upon",
        "action_description": "Panel to consult with scientists and experts, SG to facilitate with meeting facilities up to 10 days in 2025 and 10 days in 2026"
      },
      {
        "paragraph": 12,
        "action_verb": "Request",
        "action_description": "Chair of Panel to brief GA at 80th and 81st sessions"
      },
      {
        "paragraph": 13,
        "action_verb": "Decide",
        "action_description": "consider final report at 82nd session in 2027"
      }
    ]
  },
  
  "affected_programmes": [
    {
      "programme_number": 3,
      "programme_name": "Disarmament",
      "budget_section_number": "4",
      "budget_section_name": "Disarmament",
      "fascicle_reference": "A/79/6 (Sect. 4)",
      "implementing_entity": "Office for Disarmament Affairs"
    },
    {
      "programme_number": 24,
      "programme_name": "Global communications",
      "budget_section_number": "28",
      "budget_section_name": "Global communications",
      "fascicle_reference": "A/79/6 (Sect. 28)",
      "implementing_entity": "Department of Global Communications"
    },
    {
      "programme_number": 25,
      "programme_name": "Management and support services",
      "budget_section_number": "29C",
      "budget_section_name": "Office of Information and Communications Technology",
      "fascicle_reference": "A/79/6 (Sect. 29C)",
      "implementing_entity": "Office of Information and Communications Technology"
    }
  ],
  
  "deliverables": {
    "meetings": [
      {
        "type": "consultations",
        "days": 10,
        "meetings_count": 20,
        "location": "New York",
        "year": 2025,
        "interpretation_languages": 0
      },
      {
        "type": "consultations",
        "days": 10,
        "meetings_count": 20,
        "location": "New York",
        "year": 2026,
        "interpretation_languages": 0
      }
    ],
    "documentation": [
      {
        "type": "pre-session",
        "word_count": 15000,
        "languages": 6,
        "year": 2026
      },
      {
        "type": "report",
        "word_count": 40000,
        "languages": 6,
        "year": 2027
      }
    ]
  },
  
  "costs": {
    "currency": "USD",
    "recosting_status": "before_recosting",
    
    "by_year": {
      "2025": { "total": 61400, "conference_servicing": 51900, "non_conference_servicing": 9500 },
      "2026": { "total": 109800, "conference_servicing": 95100, "non_conference_servicing": 9500 },
      "2027": { "total": 128900, "conference_servicing": 115100, "non_conference_servicing": 0 }
    },
    
    "by_section": {
      "2": {
        "section_name": "General Assembly and Economic and Social Council affairs and conference management",
        "by_year": { "2025": 0, "2026": 43200, "2027": 115100 },
        "by_component": { "documentation": 158300 }
      },
      "4": {
        "section_name": "Disarmament",
        "by_year": { "2025": 9500, "2026": 9500, "2027": 0 },
        "by_component": { "experts": 19000 }
      },
      "28": {
        "section_name": "Global communications",
        "by_year": { "2025": 5900, "2026": 5900, "2027": 0 },
        "by_component": { "webcasting": 11800 }
      },
      "29C": {
        "section_name": "Office of Information and Communications Technology",
        "by_year": { "2025": 46000, "2026": 46000, "2027": 0 },
        "by_component": { "videoconference": 92000 }
      },
      "36": {
        "section_name": "Staff assessment",
        "by_year": { "2025": 0, "2026": 5200, "2027": 13800 }
      }
    },
    
    "staff_assessment": {
      "section_36_amount": 19000,
      "offset_income_section_1": 19000
    },
    
    "summary": {
      "total_2025": 61400,
      "total_excluding_staff_assessment": 61400,
      "total_including_staff_assessment": 61400,
      "contingency_fund_charge": 61400
    }
  },
  
  "posts": [],
  
  "recurrence": {
    "type": "annual_fixed_period",
    "start_year": 2025,
    "end_year": 2027,
    "sunset_clause": true,
    "sunset_description": "Panel submits final report to GA 82nd session in 2027",
    "future_years_treatment": "requirements for 2026 and subsequent years would be reflected under the following sections of the proposed programme budget for the respective years"
  },
  
  "absorption": {
    "can_absorb": false,
    "absorption_statement": "At this stage, it is not possible to identify activities within the relevant sections of the proposed programme budget for 2025 that could be terminated, deferred, curtailed or modified during 2025",
    "activities_terminable": false,
    "funding_mechanism": "contingency_fund"
  },
  
  "fifth_committee_decision": {
    "decision_symbol": "A/C.5/79/L.22 Section C",
    "outcome": "absorb_if_possible",
    "final_amount": 61400,
    "posts_approved": []
  }
}
```

---

## Example: Complex PBI with Posts (A/C.5/79/20 - Cybercrime Convention)

```json
{
  "document_identity": {
    "symbol": "A/C.5/79/20",
    "session": 79,
    "date": "2024-11-14"
  },
  
  "mandate": {
    "operative_paragraphs": [2, 4, 5, 6, 8, 9, 10, 11],
    "mandate_summary": "Adopt UN Convention against Cybercrime, designate UNODC as secretariat, continue Ad Hoc Committee work for protocol negotiation"
  },
  
  "affected_programmes": [
    {
      "programme_number": 1,
      "programme_name": "General Assembly and Economic and Social Council affairs and conference management",
      "budget_section_number": "2"
    },
    {
      "programme_number": 13,
      "programme_name": "International drug control, crime and terrorism prevention and criminal justice",
      "budget_section_number": "16",
      "implementing_entity": "UNODC"
    },
    {
      "programme_number": 28,
      "programme_name": "Safety and security",
      "budget_section_number": "34"
    }
  ],
  
  "costs": {
    "by_year": {
      "2025": { "total": 2807300 },
      "2026": { "total": 4939500 },
      "2027": { "total": 4581000 },
      "2028": { "total": 5516500 },
      "2029_and_thereafter": { "total": 4942300 },
      "2030_and_biennially_thereafter": { "total": 776200 }
    },
    "by_section": {
      "2": {
        "section_name": "GA and ECOSOC affairs and conference management",
        "by_year": { "2025": 69800, "2026": 798600, "2027": 363900, "2028": 894100 }
      },
      "16": {
        "section_name": "International drug control, crime and terrorism prevention",
        "by_year": { "2025": 2455200, "2026": 3951300, "2027": 3911600, "2028": 4104400, "2029_and_thereafter": 4060500 }
      }
    }
  },
  
  "posts": [
    {
      "count": 1,
      "grade": "P-5",
      "title": "Senior Crime Prevention and Criminal Justice Officer",
      "type": "established",
      "budget_section": "16",
      "duty_station": "Vienna",
      "effective_date": "2025-01-01",
      "end_date": null
    },
    {
      "count": 4,
      "grade": "P-4",
      "title": "Crime Prevention and Criminal Justice Officer",
      "type": "established",
      "budget_section": "16",
      "duty_station": "Vienna",
      "effective_date": "2025-01-01",
      "end_date": null
    },
    {
      "count": 9,
      "grade": "P-3",
      "title": "Various",
      "type": "established",
      "budget_section": "16",
      "duty_station": "Vienna",
      "effective_date": "2025-01-01",
      "end_date": null
    },
    {
      "count": 1,
      "grade": "D-1",
      "title": "Director",
      "type": "established",
      "budget_section": "16",
      "duty_station": "Vienna",
      "effective_date": "2027-01-01",
      "end_date": null
    },
    {
      "count": 1,
      "grade": "P-5",
      "title": "Senior Officer",
      "type": "established",
      "budget_section": "16",
      "duty_station": "Vienna",
      "effective_date": "2027-01-01",
      "end_date": null
    }
  ],
  
  "recurrence": {
    "type": "annual_open_ended",
    "start_year": 2025,
    "end_year": null,
    "sunset_clause": false,
    "renewal_mechanism": "Convention permanent, Conference of States Parties biennial"
  }
}
```

---

## Schema Design Principles

1. **Explicit over implicit**: Every relationship is explicitly captured (e.g., programme → section → entity)

2. **Hierarchical costs**: Year → Section → Component breakdown mirrors actual document structure

3. **Lifecycle awareness**: Document stage and related documents track the full PBI journey

4. **Temporal precision**: Posts and costs have explicit start/end dates where applicable

5. **Decision tracking**: Final Fifth Committee outcome may differ from original SG request

6. **Recurrence clarity**: Type + end_date + sunset_clause captures all temporal patterns

7. **Extensibility**: Additional properties can be added without breaking existing data
