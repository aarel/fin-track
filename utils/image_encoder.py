from io import BytesIO

import base64
import matplotlib.pyplot as plt


def figure_to_base64(fig: plt.Figure) -> str:
    """Convert a Matplotlib figure to a base64 PNG string usable inside an <img> src attribute."""
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    buffer.seek(0)
    encoded = base64.b64encode(buffer.read()).decode("utf-8")
    buffer.close()
    return encoded
