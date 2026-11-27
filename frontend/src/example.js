// The sample used by the "Try an example" button and the hero card.
// It triggers all 7 BugSense rules.
export const EXAMPLE_NAME = "auth_service.py";

export const EXAMPLE_CODE = `API_KEY = "sk-live-4f9a2c71"


def find_user(name, users=[]):
    log = open("users.log")
    users.append(name)
    if name is "admin":
        return eval(name)
    try:
        return users.index(name)
    except:
        pass
    return None`;