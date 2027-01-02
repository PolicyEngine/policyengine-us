"""Build a small parameter tree made in a test, by policyengine-core's own steps."""

from policyengine_core.parameters import ParameterNode
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

from policyengine_us.entities import entities as us_entities

# A test's tree has no variables to match it to, or to add abolition switches for.
STEPS_THAT_READ_VARIABLES = ("match_variable_structure", "add_abolition_switches")


def built_tree(tree: ParameterNode, without: tuple[str, ...] = ()) -> ParameterNode:
    """Return ``tree`` after core's build steps, which change it in place.

    Each node's metadata is passed on to its members where it says so, and the
    parameters are interpolated and grown. ``without`` names steps of core's to
    leave out as well.
    """

    class SystemWithThisTree(TaxBenefitSystem):
        entities = us_entities
        parameters_dir = "not read: load_parameters gives the tree"
        skipped_parameter_steps = (*STEPS_THAT_READ_VARIABLES, *without)

        def load_parameters(self, parameters_dir):
            self.parameters = tree

    return SystemWithThisTree().parameters


def with_metadata_passed_on(tree: ParameterNode) -> ParameterNode:
    """Return ``tree`` with each node's metadata passed on to its members where it
    says so, and with no value interpolated or grown."""
    return built_tree(tree, without=("interpolate", "grow"))
