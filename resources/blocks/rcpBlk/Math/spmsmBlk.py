from supsisim.RCPblk import RCPblk, RcpParam
from numpy import size


def spmsmBlk(pin: list[int], pout: list[int], params: RcpParam) -> RCPblk:
    """
    Non-salient surface PMSM model in the abc frame (forward Euler)

    Call: spmsmBlk(pin, pout, params)

    Parameters
    ----------
       pin: connected input port(s) - va, vb, vc, TL, J
       pout: connected output port(s) - ia, ib, ic, we, theta_e
       params: block's parameters - Rs, Ls, phi_f, P, B

    Returns
    -------
      Block's reprezentation RCPblk
    """

    if size(pin) != 5:
        raise ValueError("Block have 5 inputs: received %i input ports" % size(pin))

    if size(pout) != 5:
        raise ValueError("Block have 5 outputs: received %i output ports" % size(pout))

    # realPar[0] is the sample time, filled in by the code generator
    params.insert(0, RcpParam("Internal h", 0, RcpParam.Type.DOUBLE))

    # States ia, ib, we, theta_e, start at 0
    params.append(RcpParam("Internal ia", 0, RcpParam.Type.DOUBLE))
    params.append(RcpParam("Internal ib", 0, RcpParam.Type.DOUBLE))
    params.append(RcpParam("Internal we", 0, RcpParam.Type.DOUBLE))
    params.append(RcpParam("Internal theta_e", 0, RcpParam.Type.DOUBLE))

    return RCPblk("spmsm", pin, pout, [4, 0], 0, params)
