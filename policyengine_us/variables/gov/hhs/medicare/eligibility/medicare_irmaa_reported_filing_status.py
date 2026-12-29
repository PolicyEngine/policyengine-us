from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


# Keep the filing status indices and reserve one more for a missing entry.
ReportedFilingStatus = Enum(
    "ReportedFilingStatus",
    {
        **{status.name: status.value for status in FilingStatus},
        "UNREPORTED": "Unreported",
    },
)


class medicare_irmaa_reported_filing_status(Variable):
    value_type = Enum
    possible_values = ReportedFilingStatus
    default_value = ReportedFilingStatus.UNREPORTED
    entity = TaxUnit
    definition_period = YEAR
    hidden_input = True
    label = "Reported Medicare IRMAA status in a mixed set of returns"
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0601101020"
