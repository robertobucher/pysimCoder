from supsisim.RCPblk import RCPblk, RcpParam
from numpy import size


def gaussNoiseBlk(pout: list[int], params: RcpParam) -> RCPblk:
    """
    Gaussian white noise, one sample per sample time

    Call: gaussNoiseBlk(pout, params)

    Parameters
    ----------
       pout: connected output port(s)
       params: block's parameters - mean, standard deviation, seed

    Returns
    -------
      Block's reprezentation RCPblk
    """

    if size(pout) != 1:
        raise ValueError("Block should have 1 output port; received %i." % size(pout))

    seed = params[2].value
    if seed != int(seed) or seed < 0:
        raise ValueError("The seed must be an integer >= 0, got %s" % seed)
    params[2].value = int(seed)

    if params[1].value < 0:
        raise ValueError("The standard deviation must be >= 0, got %s" % params[1].value)

    params.append(RcpParam("Internal spare", 0, RcpParam.Type.DOUBLE))
    params.append(RcpParam("Internal state lo", 0, RcpParam.Type.INT))
    params.append(RcpParam("Internal state hi", 0, RcpParam.Type.INT))
    params.append(RcpParam("Internal has spare", 0, RcpParam.Type.INT))

    return RCPblk("gauss_noise", [], pout, [0, 0], 0, params)
