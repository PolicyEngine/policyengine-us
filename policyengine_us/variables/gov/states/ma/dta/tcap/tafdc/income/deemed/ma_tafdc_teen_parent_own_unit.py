from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ma_tafdc_teen_parent_own_unit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Teen parent living with their parents has their own assistance unit under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = MONTH
    # An input for a year applies to each of its months.
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # Per 106 CMR 704.320(B), a minor parent living with his or her child
        # and his or her parents may either "(1) have his or her own assistance
        # unit with his or her child; or (2) be included with his or her child
        # in the assistance unit of the parents", but must be in the parents'
        # unit if it includes a dependent child who is a sibling or half
        # sibling of the minor parent. 106 CMR 704.236 deems the parents'
        # income only under option (1).
        # True means option (1): the teen parent's own unit, with deeming.
        # False means option (2), or no teen parent living with their parents:
        # the whole SPM unit, with no deeming.
        name = "ma_tafdc_teen_parent_own_unit"
        entered = reported(spm_unit, name, period)
        if entered.all():
            return spm_unit(name, period)
        year = period.this_year
        person = spm_unit.members
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", year)
        has_teen_parent = spm_unit.any(teen_parent)
        if not has_teen_parent.any() and not entered.any():
            return has_teen_parent
        has_sibling = spm_unit.any(person("ma_tafdc_teen_parent_sibling", year))
        # Calculate TAFDC for the year under each arrangement.
        simulation = spm_unit.simulation
        own_unit = get_override_branch(
            simulation,
            "ma_tafdc_teen_parent_own_unit",
            year,
            {
                "ma_tafdc_teen_parent_effective_own_unit": np.ones(
                    spm_unit.count, dtype=bool
                )
            },
        )
        parents_unit = get_override_branch(
            simulation,
            "ma_tafdc_teen_parent_parents_unit",
            year,
            {
                "ma_tafdc_teen_parent_effective_own_unit": np.zeros(
                    spm_unit.count, dtype=bool
                )
            },
        )
        months = year.get_subperiods(MONTH)
        own_unit_benefit = sum(
            own_unit.calculate("ma_tafdc_if_claimed", month) for month in months
        )
        parents_unit_benefit = sum(
            parents_unit.calculate("ma_tafdc_if_claimed", month) for month in months
        )
        # TAFDC eligibility is monthly. With a sibling, the teen parent must be
        # in the parents' unit in each month that unit is eligible, and has
        # their own unit in the months it is not, since there is then no
        # parents' assistance unit to join. Without a sibling, the household
        # takes the arrangement that pays more over the year, and the teen
        # parent's own unit, option (1), when both pay the same (including
        # when neither is eligible).
        parents_unit_eligible = parents_unit.calculate("ma_tafdc_eligible", period)
        default = has_teen_parent & where(
            has_sibling,
            ~parents_unit_eligible,
            own_unit_benefit >= parents_unit_benefit,
        )
        if entered.any():
            return where(entered, spm_unit(name, period), default)
        return default


class ma_tafdc_teen_parent_effective_own_unit(Variable):
    # Core fills absent elections with False if any family enters one.
    # Register the calculation separately so those families still compare
    # the two grants. The comparison branches override this result directly.
    value_type = bool
    entity = SPMUnit
    label = "Massachusetts TAFDC teen parent's own unit after applying elections"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320"
    defined_for = StateCode.MA
    set_input = set_input_dispatch_by_period
    formula = ma_tafdc_teen_parent_own_unit.formula
