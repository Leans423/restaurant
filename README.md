# Final Project

## Run

Install the dependencies and start the game:

```powershell
python -m pip install -r requirements.txt
python final_p.py
```

## Configure the administrator PIN

The administrator PIN hash is kept in the local-only `.admin_pin_hash` file and is excluded from Git. To set a four-digit PIN, run this from the project folder:

```powershell
@'
import getpass
import hashlib

pin = getpass.getpass("Enter a new four-digit administrator PIN: ")
if len(pin) != 4 or not pin.isascii() or not pin.isdigit():
    raise ValueError("The PIN must be exactly four ASCII digits.")

pin_hash = hashlib.sha256(b"fi-pr-admin-pin-v1:" + pin.encode("ascii")).hexdigest()
with open(".admin_pin_hash", "w", encoding="ascii") as pin_file:
    pin_file.write(pin_hash)
'@ | python -
```

Each user who needs administrator access must configure their own local PIN. Do not commit `.admin_pin_hash`.
