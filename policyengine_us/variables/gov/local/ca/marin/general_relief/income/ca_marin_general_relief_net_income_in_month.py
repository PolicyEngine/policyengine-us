from policyengine_us.model_api import *


class ca_marin_general_relief_net_income_in_month(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Net income under the Marin County General Relief in the month"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=23"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # Net income is YEAR-defined; reading it at the monthly period
        # auto-divides the annual figure to a monthly amount.
        net_income = spm_unit("ca_marin_general_relief_net_income", period)
        # Section 4.8.2 counts unearned income in the month it is received.
        # SSI and CAPI can start or stop during the year, so replace their
        # monthly average with the month's payment.
        average_ssi = add(spm_unit, year, ["ssi"]) / MONTHS_IN_YEAR
        ssi = add(spm_unit, period, ["ssi"])
        capi = spm_unit("ca_marin_general_relief_countable_capi", period)
        if period.start >= (2026, 1, 1):
            average_capi = (
                spm_unit("ca_marin_general_relief_countable_capi", year)
                / MONTHS_IN_YEAR
            )
            return max_(net_income + ssi - average_ssi + capi - average_capi, 0)

        # Through 2025 only the annual average is available.
        average_capi = capi
        recipients_average_capi = (
            add(spm_unit, year, ["ca_capi_person"]) / MONTHS_IN_YEAR
        )
        identified = recipients_average_capi > 0
        share_of_average = where(
            identified,
            add(spm_unit, period, ["ca_capi_person"])
            / where(identified, recipients_average_capi, 1),
            1,
        )
        capi = average_capi * share_of_average
        return max_(net_income + ssi - average_ssi + capi - average_capi, 0)
