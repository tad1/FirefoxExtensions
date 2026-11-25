
class FoxctlException(Exception):
    error_code: int

class NoRunException(FoxctlException):
    error_code = 3

class ConnectionFailure(FoxctlException):
    error_code = 4
    
class ConnectionClosed(FoxctlException):
    error_code = 5

class NoResponseWithinDeadline(FoxctlException):
    error_code = 6    

class InputError(FoxctlException):
    error_code = 7
