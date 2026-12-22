"""The seven bridges of Euler's time."""

from bridges import build
from mate import Figure

fig = Figure()
fig.add(
    build(
        {
            ("Kneiphof", "Altstadt"): 2,
            ("Kneiphof", "Vorstadt"): 2,
            ("Kneiphof", "Lomse"): 1,
            ("Altstadt", "Lomse"): 1,
            ("Vorstadt", "Lomse"): 1,
        }
    )
)

if __name__ == "__main__":
    fig.write("graph_1736.pdf")
