"""The five bridges standing at the sites of Euler's problem."""

from bridges import build
from mate import Figure

fig = Figure()
fig.add(
    build(
        {
            ("Kneiphof", "Altstadt"): 1,
            ("Kneiphof", "Vorstadt"): 1,
            ("Kneiphof", "Lomse"): 1,
            ("Altstadt", "Lomse"): 1,
            ("Vorstadt", "Lomse"): 1,
        }
    )
)

if __name__ == "__main__":
    fig.write("graph_present.pdf")
