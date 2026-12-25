from policyengine_us.model_api import *


class oh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-03_20220227.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-03_20260801.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.dcy.ccap.income
        person = spm_unit.members
        receives_ssi = person("ssi", period) > 0
        is_excluded_minor_student = (
            (person("age", period.this_year) < p.countable_income.minor_age_limit)
            & person("is_full_time_student", period.this_year)
            & ~person("is_parent", period.this_year)
        )
        exclude_earnings = receives_ssi | is_excluded_minor_student
        # OAC 5180:6-1-03(J)(2)-(3): drop cents from each ordinary
        # monthly amount before adding sources or household members.
        earned = p.countable_income.earned_sources
        businesses = [
            source for source in earned if source in p.countable_income.net_loss_sources
        ]
        ordinary_sources = [
            source for source in p.countable_income.sources if source not in businesses
        ]
        monthly = 0
        for source in ordinary_sources:
            # Ohio Works First assistance is already a family amount.
            per_person = spm_unit.entity.get_variable(source).entity.is_person
            amount = person(source, period) if per_person else spm_unit(source, period)
            if source in p.countable_income.net_loss_sources:
                amount = max_(amount, 0)
            if source in earned:
                amount = where(exclude_earnings, 0, amount)
            # Restore whole dollars within two float32 steps. Apply the
            # half-cent cap in double precision so it cannot round upward.
            magnitude = np.abs(amount.astype(np.float64))
            tolerance = min_(2 * np.spacing(magnitude.astype(np.float32)), 0.005)
            dollars = np.sign(amount) * np.floor(magnitude + tolerance)
            monthly = monthly + (spm_unit.sum(dollars) if per_person else dollars)
        # Our reading of (M)(2)(b) keeps exact twelfths of annual business
        # and farm profit. Whether (J)(2) also applies remains open.
        # See candidate us-oh:pfcc-annual-profit-monthly-cents.
        profits = [max_(person(source, period), 0) for source in businesses]
        return monthly + spm_unit.sum(where(exclude_earnings, 0, sum(profits)))
