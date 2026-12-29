from policyengine_us.model_api import *


class medicare_irmaa_lived_apart_all_tax_year(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = "Spouses lived apart throughout the Medicare IRMAA tax year"
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395r.htm",
        "https://www.law.cornell.edu/cfr/text/20/418.1120#b",
        "https://www.law.cornell.edu/cfr/text/20/418.2120#b",
    )
    documentation = (
        "Provide this input for the benefit year when the IRMAA return was filed separately. "
        "Set it to true if spouses lived apart throughout the tax year used to "
        "determine Medicare Part B or Part D IRMAA, normally two years before the "
        "benefit year. Each spouse must attest separately for that year. "
        "If omitted, a separate filer uses the schedule for spouses who "
        "lived together at some point in the IRMAA tax year."
    )

    def formula(tax_unit, period, parameters):
        # Each determination needs its own attestation.
        return False
