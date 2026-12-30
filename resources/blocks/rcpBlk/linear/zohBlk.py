from supsisim.RCPblk import RCPblk, RcpParam
from numpy import size


def zohBlk(pin: list[int], pout: list[int], params: RcpParam) -> RCPblk:
    """
    Zero-order hold with a decimation factor

    Call: zohBlk(pin, pout, params)

    Parameters
    ----------
       pin: connected input port(s)
       pout: connected output port(s)
       params: block's parameters - decimation factor N

    Returns
    -------
      Block's reprezentation RCPblk
    """

    if size(pin) != 1:
        raise ValueError("Block have 1 input: received %i input ports" % size(pin))

    if size(pout) != 1:
        raise ValueError("Block have 1 output: received %i output ports" % size(pout))

    N = params[0].value
    if N != int(N) or N < 1:
        raise ValueError("The decimation factor must be an integer >= 1, got %s" % N)
    params[0].value = int(N)

    params.insert(0, RcpParam("Internal held", 0, RcpParam.Type.DOUBLE))
    params.append(RcpParam("Internal counter", 0, RcpParam.Type.INT))
    params.append(RcpParam("Internal sampled", 0, RcpParam.Type.INT))

    # One discrete state: CG_STUPD is called once per tick
    return RCPblk("zoh", pin, pout, [0, 1], 1, params)
