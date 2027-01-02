from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def income_cents(income):
    return np.floor(income.astype(np.float64) * 100 + 0.5)


def monthly_smi_threshold_cents(annual_smi, share):
    # The Connecticut chart rounds the full monthly SMI to cents before
    # multiplying by the bracket share, then rounds that result to cents.
    monthly_cents = np.floor(annual_smi.astype(np.float64) * 100 / MONTHS_IN_YEAR + 0.5)
    threshold_cents = np.floor(np.nextafter(monthly_cents * share + 0.5, np.inf))
    return threshold_cents


class ct_c4k_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.CT
    label = "Annual Connecticut Care 4 Kids state median income for the month"
    reference = (
        "https://www.ctoec.org/forms-documents/23-24-smi-standards-updated-8-28-23.pdf/",
        # PDF pages 1-4
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=1",
        # PDF pages 1-2
        "https://www.ctcare4kids.com/wp-content/uploads/2023/09/Copy-of-SMI-Chart-FFY-2024-2023-08-28-Rev.pdf#page=1",
        # PDF pages 1-2
        "https://www.ctcare4kids.com/wp-content/uploads/2024/08/SMI-Chart-FFY-2024-2025.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("ct_c4k_family_size", period)
        return where(
            size == spm_unit("spm_unit_size", period.this_year),
            spm_unit("hhs_smi", period.this_year),
            smi(size, "CT", period.this_year, parameters),
        )

    def formula_2023_10_01(spm_unit, period, parameters):
        year = period.start.year
        program_year_start = year if period.start.month >= 10 else year - 1
        size = spm_unit("ct_c4k_family_size", period)
        annual_smi = smi(size, "CT", f"{program_year_start}-10-01", parameters)
        return np.floor(np.nextafter(annual_smi, np.inf))
