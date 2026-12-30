from os.path import join


def fakeBlk():
    return join("a", "b")


def preRun(ctx):
    return "pre"
