from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


class ca_filing_status(Variable):
    value_type = Enum
    possible_values = FilingStatus
    default_value = FilingStatus.SINGLE
    entity = TaxUnit
    label = "California filing status for deductions and alternative minimum tax"
    defined_for = StateCode.CA
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=FAM&sectionNum=297.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html",
    )

    def formula(tax_unit, period, parameters):
        federal_status = tax_unit("filing_status", period)
        separate_ca_return = tax_unit("ca_files_separately", period) | tax_unit(
            "ca_separate_filer_itemizes", period
        )
        separate = separate_ca_return & (federal_status != FilingStatus.JOINT)
        return where(separate, FilingStatus.SEPARATE.index, federal_status)
