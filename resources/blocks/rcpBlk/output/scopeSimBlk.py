from supsisim.RCPblk import RCPblk, RcpParam
from supsisim.runtime.context import CTX_PLACEHOLDER


def scopeSimBlk(pin: list[int]) -> RCPblk:
    """
    Call:   scopeSimBlk(pin)

    Parameters
    ----------
       pin: connected input port(s)

    Returns
    -------
      Block's reprezentation RCPblk
    """

    return RCPblk("scopeSim", pin, [], [0, 0], 1,
                  [RcpParam("Context", CTX_PLACEHOLDER, RcpParam.Type.STR)])


def onDoubleClick(ctx):
    from supsisim.runtime.viewers import openPlotter
    openPlotter(ctx)
