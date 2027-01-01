from policyengine_us.model_api import *

# limited_business_loss deducts a loss in each of these on its own.
LOSS_SOURCES = (
    "self_employment_income",
    "sstb_self_employment_income",
    "farm_operations_income",
    "rental_income",
    "farm_rent_income",
    "estate_income",
    "partnership_s_corp_income",
)


class dc_self_employment_loss_addition(Variable):
    value_type = float
    entity = Person
    label = "DC unincorporated business loss addition"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1805.02",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_Schedule_I_021226.pdf",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/52926_D-40_12.21.21_Final_Rev011122.pdf#page=63",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-40_Booklet_Final_blk_01_23_23_Ordc.pdf#page=55",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        if not above_the_line(parameters, period, ["loss_ald"]):
            # A reform repealed the loss deduction, so federal AGI has no loss
            # to add back.
            return 0
        # Only the head's and spouse's losses are on this return. A tax-unit
        # dependent's losses are not in loss_ald, so counting them would raise
        # the addition or dilute the filers' shares of it.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        loss_person = is_head_or_spouse * max_(
            0, -person("total_self_employment_income", period)
        )
        loss_taxunit = person.tax_unit.sum(loss_person)
        # Cap at the business losses actually deducted in federal AGI after
        # section 461(l). Isolate the business part as loss_ald_person does,
        # so a loss_ald set directly is divided the same way.
        loss_ald = person.tax_unit("loss_ald", period)
        business_loss_in_ald = min_(
            person.tax_unit("limited_business_loss", period), loss_ald
        )
        # Net income alone cannot establish D-30 liability. Keep this estimate
        # until every filer with a net self-employment loss has an entry. Any other
        # loss left blank adds nothing.
        effective_loss = min_(loss_taxunit, business_loss_in_ald)
        p = parameters(period).gov.states.dc.tax.income.additions
        addition_taxunit = max_(0, effective_loss - p.self_employment_loss.threshold)
        # allocate taxunit addition in proportion to head and spouse losses
        filing_status = person.tax_unit("filing_status", period)
        is_joint = filing_status == filing_status.possible_values.JOINT
        loss_fraction = np.zeros_like(loss_person)
        mask = loss_taxunit > 0
        loss_fraction[mask] = loss_person[mask] / loss_taxunit[mask]
        addition_fraction = where(is_joint, loss_fraction, 1)
        estimate = is_head_or_spouse * addition_taxunit * addition_fraction

        # Line 6 takes the full qualifying deduction. Profit from another business
        # can hide part of it in net income, so the federal business deduction is
        # a cap only if section 461(l) or an entered loss_ald left out some loss,
        # a rental or farm loss included. loss_ald is also zero where only another
        # return enters it. If the reported amounts exceed the cap, scale both
        # filers together.
        reported = person("dc_d30_deducted_loss", period)
        qualifying = is_head_or_spouse * max_(0, reported)
        total = person.tax_unit.sum(qualifying)
        cap = max_(0, business_loss_in_ald)
        losses = 0
        for source in LOSS_SOURCES:
            losses = losses + max_(0, -person(source, period))
        all_losses = max_(loss_taxunit, person.tax_unit.sum(is_head_or_spouse * losses))
        capped = (person.tax_unit("excess_business_loss", period) > 0) | (
            all_losses - cap >= 1
        )
        over = capped & (total > cap)
        scale = np.divide(cap, total, out=np.ones_like(total), where=over)
        unanswered = person.tax_unit.any((loss_person > 0) & (reported < 0))
        return where(unanswered, estimate, qualifying * scale)
