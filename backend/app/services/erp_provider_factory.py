"""Company-scoped ERP provider selection; never retries with another source."""
from ..models import CompanyAnalysisSettings
from .erp_demo_provider import VersionedDemoERPProvider
from .external_erp_provider import ExternalERPProvider


def selected_erp_source(db, company_id):
    settings = db.get(CompanyAnalysisSettings, company_id)
    preferences = settings.data_preferences if settings and settings.data_preferences else {}
    source = preferences.get("erp_source", "demo")
    return source if source in {"demo", "external"} else "demo"


def select_erp_provider(db, user):
    settings = db.get(CompanyAnalysisSettings, user.company_id) if user.company_id else None
    preferences = settings.data_preferences if settings and settings.data_preferences else {}
    if preferences.get("include_erp") is not True:
        return None
    if preferences.get("erp_source", "demo") == "external":
        return ExternalERPProvider()
    return VersionedDemoERPProvider()
