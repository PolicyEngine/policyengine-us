from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.eligibility.ca_marin_general_relief_separate_spouses import (
    monthly_income,
)
from policyengine_us.variables.gov.local.ca.marin.general_relief.income.ca_marin_general_relief_net_income import (
    case_income,
)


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
        annual, included = case_income(spm_unit, year, parameters)
        # A directly supplied net total may also be unallocable.
        included = included | spm_unit.project(
            ~np.isclose(annual, net_income * MONTHS_IN_YEAR, rtol=0, atol=0.005)
        )
        person = spm_unit.members
        average_ssi = spm_unit.sum(person("ssi", year) * included) / MONTHS_IN_YEAR
        ssi = spm_unit.sum(person("ssi", period) * included)
        # The unit's CAPI follows the months of its recipients' payments. It is
        # spread evenly when no recipient is identified.
        average_capi = spm_unit("ca_marin_general_relief_countable_capi", period)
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
        pooled = max_(net_income + ssi - average_ssi + capi - average_capi, 0)
        separate = spm_unit("ca_marin_general_relief_separate_spouses", period)
        if not separate.any():
            return pooled
        # Deduct only the recipient's income when the individual amounts
        # explain the total. Keep unassigned deductions in the pooled
        # income calculation without pooling property or savings.
        paid = person("ca_marin_general_relief_payable_person", period)
        own = monthly_income(person, year)
        assigned = round_to_cents(spm_unit.sum(own) * MONTHS_IN_YEAR)
        net = spm_unit("ca_marin_general_relief_net_income", year)
        return where(
            separate & (assigned == round_to_cents(net)),
            spm_unit.sum(paid * own),
            pooled,
        )
