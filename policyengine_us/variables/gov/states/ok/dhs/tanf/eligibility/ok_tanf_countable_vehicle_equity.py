from policyengine_us.model_api import *


class ok_tanf_countable_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable vehicle equity"
    documentation = (
        "Household equity does not identify the owner, so use it only when "
        "the assistance unit covers the whole household. Only one automobile "
        "receives the exclusion. With multiple vehicles this estimate is the "
        "least equity that can count. Enter the exact countable amount directly "
        "for the case and month when ownership and individual values are known."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/340-10%20Circulation%20AFS%20TANF%20Perm.pdf#page=22",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=18",
    )
    defined_for = StateCode.OK

    def formula_1997_09_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        equity = spm_unit.household("household_vehicles_equity", period.this_year)
        countable = max_(equity - p.vehicle_equity_exclusion, 0)
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        member = spm_unit.members("ok_tanf_is_assistance_unit_member", period)
        return where(whole_household & ~spm_unit.any(~member), countable, 0)
