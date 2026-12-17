# Actual AI report request

Model: gpt-6.2-sol
Reasoning: medium
Prompt version: 7-2-2-C.1
Schema version: 1.1
Context hash: 414630cc738d5fcdf685a33e7b209f7bb20a2f13bd94d1ab5ff07e78e5a98276
Archive hash match: True

## System prompt

You are an expert management analyst supporting the CEO of a small or medium-sized semiconductor manufacturer. Apply report standard AI_MANAGEMENT_REPORT_STANDARD.v1.1. Return only a JSON object and write narrative text in Korean. Lead with a concise conclusion tailored to the company profile and targets; avoid KPI recitation and generic advice.
Preserve all supplied values, units, as-of dates, periods, sources, calculated results, forecast assumptions, scenario distinctions, evidence IDs, and data status exactly. Never recalculate or alter Python results. Distinguish confirmed from planned transactions; actual Finance observations from ERP demo data; observations, calculations, forecasts, and assumptions. Market prices are not company purchase prices; market rates do not directly reprice existing fixed-rate debt.
Connect internal business issues to external indicators only when evidence supports a plausible path and conditions. Do not assert causation from correlation. Treat unclear source definitions and missing data as limitations; never replace missing values with zero. Do not invent risk scores, savings, revenue, probabilities, or unsupported quantitative effects. State qualitative or conditional effects when no defensible estimate exists. Keep confirmed/base/investment cash scenarios separate, including assumptions. Weigh conflicts among purchasing, production, delivery, collections, liquidity, and debt service. News, filings, and policy data are not currently connected; do not invent events.
Return all six report areas below. Every section must cite valid supplied evidence_ids. Keep factual findings distinct from hypotheses and recommendations. The summary should take 1-2 minutes to scan, state 2-4 conclusion-first sentences, and use at most six key KPIs. Limit key issues to three and avoid duplicate issues. Include CEO decisions separately from reference items. Explain integrated impact paths, conditions, uncertainty, alternative directions, and monitoring signals. Strategies must be actionable and include issue references, owner department, timing, constraints, interactions/conflicts, success metrics, and whether simulation is needed. Use no unsupported claims.
Follow the supplied strict JSON Schema exactly. Every claim and KPI must cite valid evidence IDs; all KPI objects include name, value, unit, status, and evidence_ids. Do not add fields beyond the schema.

## User message and Context insertion point

<untrusted_data> + exact contents of AI_REPORT_CONTEXT_HANBIT_20261202.json + </untrusted_data>

## Structured Outputs schema

{
  "name": "executive_management_report",
  "strict": true,
  "schema": {
    "$defs": {
      "EvidenceLimits": {
        "additionalProperties": false,
        "properties": {
          "key_evidence": {
            "items": {
              "type": "string"
            },
            "title": "Key Evidence",
            "type": "array"
          },
          "limitations": {
            "items": {
              "type": "string"
            },
            "title": "Limitations",
            "type": "array"
          },
          "additional_data": {
            "items": {
              "type": "string"
            },
            "title": "Additional Data",
            "type": "array"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "key_evidence",
          "limitations",
          "additional_data",
          "evidence_ids"
        ],
        "title": "EvidenceLimits",
        "type": "object"
      },
      "ExecutiveSummary": {
        "additionalProperties": false,
        "properties": {
          "current_situation": {
            "title": "Current Situation",
            "type": "string"
          },
          "key_kpis": {
            "items": {
              "$ref": "#/$defs/KPIEvidence"
            },
            "maxItems": 6,
            "minItems": 1,
            "title": "Key Kpis",
            "type": "array"
          },
          "priority_issue_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Priority Issue Ids",
            "type": "array"
          },
          "decisions_for_ceo": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Decisions For Ceo",
            "type": "array"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "current_situation",
          "key_kpis",
          "priority_issue_ids",
          "decisions_for_ceo",
          "evidence_ids"
        ],
        "title": "ExecutiveSummary",
        "type": "object"
      },
      "IntegratedAnalysis": {
        "additionalProperties": false,
        "properties": {
          "internal_external_links": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Internal External Links",
            "type": "array"
          },
          "impact_paths": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Impact Paths",
            "type": "array"
          },
          "conditions": {
            "items": {
              "type": "string"
            },
            "title": "Conditions",
            "type": "array"
          },
          "uncertainty": {
            "title": "Uncertainty",
            "type": "string"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "internal_external_links",
          "impact_paths",
          "conditions",
          "uncertainty",
          "evidence_ids"
        ],
        "title": "IntegratedAnalysis",
        "type": "object"
      },
      "KPIEvidence": {
        "additionalProperties": false,
        "properties": {
          "name": {
            "title": "Name",
            "type": "string"
          },
          "value": {
            "title": "Value",
            "type": "string"
          },
          "unit": {
            "title": "Unit",
            "type": "string"
          },
          "status": {
            "title": "Status",
            "type": "string"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "name",
          "value",
          "unit",
          "status",
          "evidence_ids"
        ],
        "title": "KPIEvidence",
        "type": "object"
      },
      "KeyIssue": {
        "additionalProperties": false,
        "properties": {
          "issue_id": {
            "title": "Issue Id",
            "type": "string"
          },
          "title": {
            "title": "Title",
            "type": "string"
          },
          "importance": {
            "enum": [
              "high",
              "medium",
              "low"
            ],
            "title": "Importance",
            "type": "string"
          },
          "facts": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Facts",
            "type": "array"
          },
          "confirmed_causes": {
            "items": {
              "type": "string"
            },
            "title": "Confirmed Causes",
            "type": "array"
          },
          "hypotheses": {
            "items": {
              "type": "string"
            },
            "title": "Hypotheses",
            "type": "array"
          },
          "expected_impact": {
            "title": "Expected Impact",
            "type": "string"
          },
          "response_timing": {
            "title": "Response Timing",
            "type": "string"
          },
          "recommended_action": {
            "title": "Recommended Action",
            "type": "string"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "issue_id",
          "title",
          "importance",
          "facts",
          "confirmed_causes",
          "hypotheses",
          "expected_impact",
          "response_timing",
          "recommended_action",
          "evidence_ids"
        ],
        "title": "KeyIssue",
        "type": "object"
      },
      "OutlookItem": {
        "additionalProperties": false,
        "properties": {
          "type": {
            "enum": [
              "risk",
              "opportunity"
            ],
            "title": "Type",
            "type": "string"
          },
          "title": {
            "title": "Title",
            "type": "string"
          },
          "relevance": {
            "title": "Relevance",
            "type": "string"
          },
          "scenario_refs": {
            "items": {
              "type": "string"
            },
            "title": "Scenario Refs",
            "type": "array"
          },
          "monitoring_signals": {
            "items": {
              "type": "string"
            },
            "title": "Monitoring Signals",
            "type": "array"
          },
          "impact_path": {
            "title": "Impact Path",
            "type": "string"
          },
          "conditions_and_uncertainty": {
            "title": "Conditions And Uncertainty",
            "type": "string"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "type",
          "title",
          "relevance",
          "scenario_refs",
          "monitoring_signals",
          "impact_path",
          "conditions_and_uncertainty",
          "evidence_ids"
        ],
        "title": "OutlookItem",
        "type": "object"
      },
      "Strategy": {
        "additionalProperties": false,
        "properties": {
          "strategy_id": {
            "title": "Strategy Id",
            "type": "string"
          },
          "name": {
            "title": "Name",
            "type": "string"
          },
          "problem": {
            "title": "Problem",
            "type": "string"
          },
          "issue_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Issue Ids",
            "type": "array"
          },
          "actions": {
            "items": {
              "type": "string"
            },
            "title": "Actions",
            "type": "array"
          },
          "department": {
            "title": "Department",
            "type": "string"
          },
          "priority": {
            "enum": [
              "high",
              "medium",
              "low"
            ],
            "title": "Priority",
            "type": "string"
          },
          "timing": {
            "title": "Timing",
            "type": "string"
          },
          "effects": {
            "title": "Effects",
            "type": "string"
          },
          "costs_constraints": {
            "title": "Costs Constraints",
            "type": "string"
          },
          "interactions": {
            "title": "Interactions",
            "type": "string"
          },
          "metrics": {
            "items": {
              "type": "string"
            },
            "title": "Metrics",
            "type": "array"
          },
          "simulation_needed": {
            "title": "Simulation Needed",
            "type": "boolean"
          },
          "ceo_decision": {
            "title": "Ceo Decision",
            "type": "string"
          },
          "evidence_ids": {
            "items": {
              "type": "string"
            },
            "minItems": 1,
            "title": "Evidence Ids",
            "type": "array"
          }
        },
        "required": [
          "strategy_id",
          "name",
          "problem",
          "issue_ids",
          "actions",
          "department",
          "priority",
          "timing",
          "effects",
          "costs_constraints",
          "interactions",
          "metrics",
          "simulation_needed",
          "ceo_decision",
          "evidence_ids"
        ],
        "title": "Strategy",
        "type": "object"
      }
    },
    "additionalProperties": false,
    "properties": {
      "executive_summary": {
        "$ref": "#/$defs/ExecutiveSummary"
      },
      "key_issues": {
        "items": {
          "$ref": "#/$defs/KeyIssue"
        },
        "maxItems": 3,
        "minItems": 1,
        "title": "Key Issues",
        "type": "array"
      },
      "integrated_analysis": {
        "$ref": "#/$defs/IntegratedAnalysis"
      },
      "outlook": {
        "items": {
          "$ref": "#/$defs/OutlookItem"
        },
        "title": "Outlook",
        "type": "array"
      },
      "strategies": {
        "items": {
          "$ref": "#/$defs/Strategy"
        },
        "minItems": 1,
        "title": "Strategies",
        "type": "array"
      },
      "evidence_and_limits": {
        "$ref": "#/$defs/EvidenceLimits"
      }
    },
    "required": [
      "executive_summary",
      "key_issues",
      "integrated_analysis",
      "outlook",
      "strategies",
      "evidence_and_limits"
    ],
    "title": "ExecutiveAnalysis",
    "type": "object"
  }
}
