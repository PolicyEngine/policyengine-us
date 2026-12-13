from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    inferred_parents,
    linked_parents,
)


class mo_tanf_is_parent_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF parent of a dependent child"
    documentation = (
        "Whether this person is the biological or adoptive parent of a "
        "dependent child in January. Verified parent IDs resolve within the "
        "child's household. Use mo_tanf_parent_1_is_verified and "
        "mo_tanf_parent_2_is_verified to identify established relationships. "
        "When both parent IDs are unknown, the model infers parenthood in "
        "the child's tax unit from is_parent and a 12- to 50-year age gap. "
        "An explicit annual input overrides relationship inference. Set it "
        "for every applicable parent because unspecified people default to "
        "false in that year. Membership across tax units still requires a "
        "child's link. Verified links use the current month's dependent "
        "children for cash assistance, which is budgeted by SPM unit."
    )
    definition_period = YEAR
    reference = (
        "https://my.mo.gov/cms_fsd?id=kb_article_view&sys_kb_id=98e1ef0c1b543650ba12657ae54bcbd1",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf#page=30",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        dependent_child = person("mo_tanf_dependent_child", period.first_month)
        return linked_parents(person, period, dependent_child) | inferred_parents(
            person, period, dependent_child
        )
