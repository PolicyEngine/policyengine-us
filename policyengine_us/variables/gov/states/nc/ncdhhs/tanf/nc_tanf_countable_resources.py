from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import cash_assets_without
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_excluded_non_parent_adult import (
    may_be_unnamed_parent,
)
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_non_parent_caretaker import (
    established_stepparent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable resources"
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://regulations.justia.com/states/north-carolina/title-10a/chapter-71/subchapter-w/section-0400/section-71w-0407",
        # PDF pages 6-7
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=6",
        # PDF pages 1-4
        "https://policies.ncdhhs.gov/wp-content/uploads/wf115.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=1",
    )
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        # 10A NCAC 71W .0407(d)-(e) and Work First Manual section 115, II:
        # cash, checking and savings accounts, stocks, bonds and mutual fund
        # shares count; motor vehicles, real property and retirement funds do
        # not. Simplification: .0407(d)(3) and (e)(5) exclude the part of a
        # checking account that is the month's income deposited for the
        # family's needs, but bank_account_assets has no such split, so the
        # full balance counts.
        # .0407(b)(1)-(2): a parent's resources count unless the parent
        # receives SSI, and a child's count only if the child is in the
        # payment. The excluded members' share is subtracted
        # from the unit aggregate, so households that supply only
        # spm_unit_cash_assets keep the aggregate behavior.
        # .0407(b) omits non-parent caretakers and their spouses. Exclude
        # their savings alongside those of other excluded members below.
        person = spm_unit.members
        excluded = person("nc_tanf_ssi_recipient", period)
        # WF-115 I.C counts excluded parents' assets. WF-111 determines
        # which children may be included in the payment.
        if period.start >= (2017, 2, 1):
            p = parameters(period).gov.states.nc.ncdhhs.tanf
            is_child = person("age", period) < p.eligibility.age_limit
            qualified = person("nc_tanf_immigration_status_eligible", period)
            # WF-115 I.C.2 counts the savings of "any parent" left out for
            # immigration status, a minor parent included. A named parent's
            # own blank ids cannot make their children possible parents.
            named_parent = is_parent_of_child_in_spm_unit(person, period, is_child)
            minor_parent = named_parent | (
                ~person.spm_unit.any(~is_child)
                & may_be_unnamed_parent(person, period, is_child & ~named_parent)
            )
            # WF-104 p. 5 includes stepparents. Their resources still
            # count under WF-115 I.C if their own status excludes them.
            outside = person("nc_tanf_excluded_non_parent_adult", period)
            if np.any(outside):
                outside = outside & ~established_stepparent(person, period, is_child)
            excluded = (
                excluded
                | (is_child & ~qualified & ~minor_parent)
                | outside
                | person("nc_tanf_non_parent_caretaker", period)
            )
        # Read the components from spm_unit_cash_assets.adds, so the
        # subtraction removes exactly the excluded members' share.
        components = spm_unit.simulation.tax_benefit_system.get_variable(
            "spm_unit_cash_assets"
        ).adds
        return cash_assets_without(spm_unit, period, excluded, components)
