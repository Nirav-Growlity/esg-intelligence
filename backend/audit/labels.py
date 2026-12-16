"""Words for rows written without a summary (audit.md O3 step 7).

Only the server needs these: it builds the fallback summary. Every other label is the
frontend's, from the shared message files.
"""

import re
from datetime import date

# Old and new action strings both live in the table, so both map to the same word.
ACTIONS = {
    "logout": "Logout",
    "login": "Login",
    "insert": "Added",
    "create": "Added",
    "update": "Updated",
    "save": "Saved",
    "draft": "Saved draft",
    "delete": "Deleted",
    "submit": "Submitted",
    "resubmit": "Resubmitted",
    "verify": "Verified",
    "launch": "Launched",
    "close": "Closed",
    "reopen": "Reopened",
    "restore": "Restored",
    "revoke": "Cancelled",
    "approve": "Approved",
    "publish": "Published",
    "review": "Reviewed",
    "send": "Sent",
    "send_actions": "Sent actions",
    "respond": "Responded",
    "consent": "Consented",
    "resend_login": "Resent login",
    "request_extension": "Requested extension",
    "approve_extension": "Approved extension",
    "activate": "Turned on",
    "deactivate": "Turned off",
    "login_failed": "Failed sign-in",
    "impersonate_start": "Started login as",
    "impersonate_stop": "Stopped login as",
    "invite": "Invited",
    "import": "Imported",
    "export": "Exported",
    "generate_report": "Generated report",
    "ghg_approval_approved": "Approved",
    "esg_approval_approved": "Approved",
    "ghg_approval_rejected": "Rejected",
    "esg_approval_rejected": "Rejected",
    "esg_count_changed_rejected": "Auto-rejected",
    "ghg_approval_self_override": "Self-approved",
    "esg_approval_self_override": "Self-approved",
    "ghg_approval_enabled": "Approvals turned on",
    "maker_checker_disabled_delete": "Approvals turned off",
    "esg_question_packet_insert": "Added",
    "esg_question_packet_update": "Updated",
    "esg_question_packet_cascade_delete": "Auto-deleted",
    "esg_question_packet_restore": "Restored",
    # Staff change and edit-access requests; their rows always carry a summary today.
    "change_request": "Asked for approval",
    "change_approve": "Approved",
    "change_reject": "Rejected",
    "change_approve_failed": "Approve failed",
    "org_access_request": "Requested edit access",
    "org_access_cancel": "Cancelled",
    "org_access_approve": "Gave edit access",
    "org_access_reject": "Refused edit access",
    "org_access_revoke": "Ended edit access",
    "EF_BULK_IMPORT": "Bulk import",
    "EF_YEAR_CLONE": "Cloned year",
}

OBJECT_TYPES = {
    "entries": "GHG entry",
    "ghg_protocol_entries": "GHG Protocol entry",
    "esg_entries": "ESG Score answer",
    "esg_data_management": "ESG data",
    "corporate_disclosures": "Corporate disclosure",
    "esg_data_management_question_values": "ESG data",
    "corporate_disclosures_question_values": "Corporate disclosure",
    "esg_data_management_question_packet": "ESG data",
    "corporate_disclosures_question_packet": "Corporate disclosure",
    "ghg_approval_setting": "Approval setting",
    "admin_activity_logs": "Admin activity",
    "admin_change_requests": "Change request",
    "admin_org_access_requests": "Edit access request",
    "organizations": "Organization",
    "feature_access": "Feature access",
    "site_operational_metrics": "Operational metric",
    "emission_factors": "Emission factor",
    "materiality_stakeholders": "Stakeholder",
    "materiality_surveys": "Survey",
    "materiality_survey_responses": "Survey response",
    "materiality_questions": "Materiality question",
    "org_materiality_questions": "Custom question",
    "materiality_topics": "Materiality topic",
    "materiality_frameworks": "Materiality framework",
    "materiality_assessment": "Materiality report",
    "ma_stakeholders": "Stakeholder",
    "ma_assessments": "Materiality assessment",
    "ma_invitations": "Survey invitation",
    "sa_org_suppliers": "Supplier",
    "sa_questions": "Supplier question",
    "sa_questionnaires": "Questionnaire",
    "sa_campaigns": "Questionnaire send",
    "sa_assessments": "Supplier review",
    "sa_actions": "Corrective action",
    "kpi_scope_settings": "KPI monitoring setup",
    "kpi_tracking": "KPI",
    "kpi_custom": "Custom KPI",
    "kpi_custom_values": "Custom KPI value",
    "users": "User",
    "audit_logs": "Audit log",
    "audit_log_archives": "Archived audit log",
}

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def humanize(key: str) -> str:
    words = re.sub(r"[_-]+", " ", re.sub(r"([a-z])([A-Z])", r"\1 \2", key)).strip().lower()
    return words[:1].upper() + words[1:]


def fallback_summary(
    action: str, object_type: str, ques_label: str | None, period_start: date | None
) -> str:
    what = f"{ACTIONS.get(action) or humanize(action)} "
    what += OBJECT_TYPES.get(object_type) or humanize(object_type)
    month = f"{MONTHS[period_start.month - 1]} {period_start.year}" if period_start else None
    return " · ".join(part for part in (what, ques_label, month) if part)
