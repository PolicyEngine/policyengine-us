from fractions import Fraction

import numpy as np

# PolicyEngine Core stores every float variable as float32. Rounding a float32
# wage to the cent recovers its exact cents below $131,072, but above $131,072
# float32 cannot always distinguish adjacent cents: it stores both $150,000.23
# and $150,000.24 as $150,000.234375. The Montana UI variables therefore read
# each wage input as a range of whole cents: the cents float32 stores as that
# amount or, when float32 stores no whole cent as the amount (as for
# $31,000.004, which only happens below $131,072), its nearest cent. A wage
# record fails a consistency check only when no single tuple in the three
# ranges passes it. Each statutory test then takes the feasible tuple that
# favors the claimant. For a whole-cent amount below $131,072 the range holds
# one amount, the exact cents.


def cent_range(amount):
    """Lowest and highest whole cents that float32 stores as this amount,
    or the nearest cent when it stores no whole cent as it.

    PolicyEngine Core stores every float variable as float32. For a whole-cent
    amount entered directly, the range holds exactly that amount below
    $131,072. Above $131,072 float32 cannot always tell adjacent cents apart:
    it stores both $150,000.23 and $150,000.24 as $150,000.234375, and the
    range holds both. The model rounds the stored value to the nearest cent
    only when float32 stores no whole cent as that value (an amount that is
    not a whole cent, such as imputed microdata, below $131,072); otherwise
    it uses the compatible whole-cent range.
    """
    stored = np.asarray(amount, dtype=np.float32)
    below = np.nextafter(stored, np.float32(-np.inf)).astype(np.float64)
    above = np.nextafter(stored, np.float32(np.inf)).astype(np.float64)
    exact = stored.astype(np.float64)
    # The amounts float32 stores as this value lie between the midpoints to
    # its neighbors, whose spacing halves just below a power of two. Both
    # sums and products are exact in float64.
    low = np.ceil((exact + below) * 50)
    high = np.floor((exact + above) * 50)
    # A midpoint cent belongs to this value only if float32 rounds it here.
    low = np.where((low / 100).astype(np.float32) != stored, low + 1, low)
    high = np.where((high / 100).astype(np.float32) != stored, high - 1, high)
    # When float32 stores no whole cent as this value (an amount between two
    # cents, such as $31,000.004), read it as its nearest cent.
    between = low > high
    nearest = np.round(exact * 100)
    low = np.where(between, nearest, low)
    high = np.where(between, nearest, high)
    return (
        low.astype(np.int64).astype(object),
        high.astype(np.int64).astype(object),
    )


def joint_wage_extrema(base_range, high_range, second_range):
    """Claimant-favorable extrema among consistent quarterly wage tuples.

    A tuple ``(B, H, S)`` is consistent when ``0 <= S <= H`` and
    ``H + S <= B <= H + 3 * S``. Returns feasibility, the largest B, the
    largest H + S, and the numerator and denominator of the largest B / H.
    Values are Python integers so cross-products cannot overflow.
    """
    base_low, base_high, high_low, high_high, second_low, second_high = (
        np.broadcast_arrays(
            base_range[0],
            base_range[1],
            high_range[0],
            high_range[1],
            second_range[0],
            second_range[1],
        )
    )
    shape = base_low.shape
    feasible = np.zeros(shape, dtype=bool)
    max_base = np.zeros(shape, dtype=object)
    max_top_two = np.zeros(shape, dtype=object)
    ratio_num = np.zeros(shape, dtype=object)
    ratio_den = np.ones(shape, dtype=object)

    arrays = [
        array.reshape(-1)
        for array in (
            base_low,
            base_high,
            high_low,
            high_high,
            second_low,
            second_high,
        )
    ]
    outputs = [
        array.reshape(-1)
        for array in (feasible, max_base, max_top_two, ratio_num, ratio_den)
    ]
    for index, values in enumerate(zip(*arrays)):
        b_low, b_high, h_low, h_high, s_low, s_high = map(int, values)
        for high in range(max(h_low, 1), h_high + 1):
            # For this H, these are exactly the S values for which the
            # statutory interval [H + S, H + 3S] meets B's input range.
            low_second = max(s_low, 0, (b_low - high + 2) // 3)
            high_second = min(s_high, high, b_high - high)
            if low_second > high_second:
                continue
            second = high_second
            base = min(b_high, high + 3 * second)
            if base < max(b_low, high + second):
                continue
            outputs[0][index] = True
            outputs[1][index] = max(outputs[1][index], base)
            outputs[2][index] = max(outputs[2][index], high + second)
            if base * outputs[4][index] > outputs[3][index] * high:
                outputs[3][index] = base
                outputs[4][index] = high
    return feasible, max_base, max_top_two, ratio_num, ratio_den


def decimal_fraction(value):
    """A parameter's decimal value as an exact fraction, such as 251/25,000
    for 0.01004, which a float holds only approximately."""
    return Fraction(str(float(value)))
