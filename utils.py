import random
import string

# ── Word Banks ────────────────────────────────────────────────────────────────

ADJECTIVES = [
    # Stealth / mystery
    "Silent", "Hidden", "Mysterious", "Secret", "Shadow", "Ghost", "Phantom",
    "Veiled", "Cloaked", "Invisible", "Covert", "Masked", "Lurking", "Unseen",
    # Nature / elements
    "Frozen", "Blazing", "Stormy", "Crimson", "Azure", "Golden", "Obsidian",
    "Amber", "Emerald", "Scarlet", "Ivory", "Sapphire", "Jade", "Copper",
    "Solar", "Lunar", "Cosmic", "Astral", "Tidal", "Glacial", "Volcanic",
    # Power / strength
    "Iron", "Steel", "Titanium", "Savage", "Fierce", "Relentless", "Unyielding",
    "Ruthless", "Fearless", "Unstoppable", "Supreme", "Eternal", "Ancient",
    "Immortal", "Invincible", "Almighty", "Primal", "Feral", "Rampant",
    # Speed / agility
    "Swift", "Rapid", "Blazing", "Nimble", "Agile", "Turbo", "Hyper",
    "Flash", "Sonic", "Quantum", "Blitz", "Reckless", "Dashing",
    # Darkness / edge
    "Dark", "Midnight", "Void", "Abyssal", "Hollow", "Grim", "Dread",
    "Cursed", "Wicked", "Sinister", "Dire", "Bleak", "Vile", "Ominous",
    # Misc cool
    "Neon", "Digital", "Electric", "Plasma", "Cyber", "Binary", "Rogue",
    "Stealthy", "Cunning", "Valiant", "Noble", "Royal", "Arcane", "Mystic",
    "Astute", "Icy", "Burning", "Radiant", "Glowing", "Thunder", "Storm",
]

ANIMALS = [
    # Predators
    "Fox", "Wolf", "Tiger", "Lion", "Panther", "Jaguar", "Leopard", "Cheetah",
    "Bear", "Grizzly", "Wolverine", "Viper", "Cobra", "Mamba", "Python",
    # Birds
    "Eagle", "Hawk", "Falcon", "Raven", "Crow", "Owl", "Osprey", "Condor",
    "Vulture", "Harpy", "Kite", "Peregrine", "Phoenix",
    # Sea
    "Shark", "Barracuda", "Orca", "Manta", "Kraken", "Leviathan", "Piranha",
    "Stingray", "Swordfish", "Marlin", "Cuttlefish",
    # Mythical / fierce
    "Dragon", "Griffin", "Hydra", "Wyvern", "Basilisk", "Chimera", "Cerberus",
    "Manticore", "Behemoth", "Titan",
    # Small but fierce
    "Scorpion", "Tarantula", "Mantis", "Hornet", "Wasp", "Badger",
    "Weasel", "Ferret", "Mongoose",
    # Wild / exotic
    "Rhino", "Buffalo", "Mammoth", "Gorilla", "Jackal", "Hyena", "Lynx",
    "Cougar", "Puma", "Dingo", "Boar", "Stallion", "Mustang", "Bison",
]

NATURE_NOUNS = [
    "Storm", "Thunder", "Lightning", "Blizzard", "Tornado", "Typhoon",
    "Avalanche", "Glacier", "Volcano", "Inferno", "Tsunami", "Eclipse",
    "Aurora", "Nebula", "Comet", "Meteor", "Quasar", "Pulsar", "Nova",
    "Zenith", "Abyss", "Void", "Horizon", "Apex", "Summit", "Pinnacle",
    "Vortex", "Tempest", "Cyclone", "Gale", "Torrent", "Cascade",
]

TECH_WORDS = [
    "Cipher", "Nexus", "Matrix", "Proxy", "Node", "Vector", "Vertex",
    "Axiom", "Hex", "Core", "Byte", "Pixel", "Grid", "Pulse", "Surge",
    "Flux", "Rift", "Shard", "Spark", "Glitch", "Reboot", "Cache",
    "Token", "Daemon", "Kernel", "Sector", "Orbit", "Relay", "Signal",
    "Beacon", "Phantom", "Wraith", "Specter", "Cipher", "Rune",
]

FIRST_NAMES = [
    "Axel", "Zane", "Kai", "Rex", "Ace", "Blaze", "Drake", "Finn",
    "Grim", "Haze", "Jett", "Knox", "Lux", "Mace", "Nash", "Onyx",
    "Pike", "Quinn", "Rook", "Sage", "Talon", "Ursa", "Vex", "Wade",
    "Xena", "Yael", "Zion", "Aria", "Cade", "Dusk", "Ember", "Frost",
    "Skye", "Storm", "Thorn", "Vane", "Wren", "Zara", "Bane", "Colt",
]

LAST_NAMES = [
    "Ashford", "Blackwood", "Cromwell", "Darkmore", "Everett", "Falconer",
    "Grimshaw", "Holloway", "Ironside", "Jarvis", "Kessler", "Lockwood",
    "Mercer", "Nightingale", "Orwell", "Prescott", "Quill", "Ravenswood",
    "Steele", "Thornton", "Underwood", "Vance", "Whitmore", "Xander",
    "York", "Zenith", "Archer", "Blackthorn", "Cross", "Davenport",
    "Eldridge", "Flint", "Greystone", "Hawthorne", "Inkwell",
]

CODE_PREFIXES = ["usr", "op", "agt", "sys", "cmd", "dev", "net", "hex", "bin", "pkt"]

# ── Generators ────────────────────────────────────────────────────────────────

def generate_random_identity_classic():
    """Classic adjective + animal + number (original style, greatly expanded)."""
    return (
        f"{random.choice(ADJECTIVES)}"
        f"{random.choice(ANIMALS)}"
        f"{random.randint(100, 999)}"
    )


def generate_codename():
    """Two-word codename: adjective + nature/tech noun, no numbers."""
    pool = NATURE_NOUNS + TECH_WORDS
    return f"{random.choice(ADJECTIVES)}{random.choice(pool)}"


def generate_handle():
    """Lowercase handle with underscore, common in online communities."""
    adj = random.choice(ADJECTIVES).lower()
    noun = random.choice(ANIMALS + NATURE_NOUNS).lower()
    suffix = random.choice(["", f"_{random.randint(1, 99)}", f"_{random.randint(1000, 9999)}"])
    return f"{adj}_{noun}{suffix}"


def generate_agent_id():
    """Spy/agent style: prefix + uppercase letters + digits."""
    prefix = random.choice(CODE_PREFIXES).upper()
    letters = "".join(random.choices(string.ascii_uppercase, k=2))
    digits = f"{random.randint(0, 9999):04d}"
    return f"{prefix}-{letters}{digits}"


def generate_human_name():
    """Realistic-sounding first + last name."""
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def generate_title_name():
    """Dramatic title like 'The Crimson Falcon' or 'The Iron Vortex'."""
    noun = random.choice(ANIMALS + NATURE_NOUNS + TECH_WORDS)
    return f"The {random.choice(ADJECTIVES)} {noun}"


def generate_initials_name():
    """Short 3–4 char initials tag like 'SFX' or 'ZRQT'."""
    length = random.randint(3, 4)
    return "".join(random.choices(string.ascii_uppercase, k=length))


def generate_number_name():
    """Pure numeric ID with optional prefix letter."""
    prefix = random.choice(string.ascii_uppercase)
    return f"{prefix}{random.randint(10000, 99999)}"


def generate_mixed_name():
    """Combines styles: e.g. 'DarkFalcon_7K' or 'NeonViper#42'."""
    base = f"{random.choice(ADJECTIVES)}{random.choice(ANIMALS)}"
    tag = random.choice([
        f"_{random.randint(1, 99)}",
        f"#{random.randint(10, 9999)}",
        f".{random.choice(string.ascii_uppercase)}{random.randint(1, 9)}",
        f"_{random.choice(string.ascii_uppercase)}{random.randint(10, 99)}",
    ])
    return base + tag


def generate_batch(n: int = 10, style: str = "random") -> list[str]:
    """
    Generate n unique identities.

    style options:
        "random"    – picks a random generator each time (default)
        "classic"   – generate_random_identity
        "codename"  – generate_codename
        "handle"    – generate_handle
        "agent"     – generate_agent_id
        "human"     – generate_human_name
        "title"     – generate_title_name
        "initials"  – generate_initials_name
        "number"    – generate_number_name
        "mixed"     – generate_mixed_name
    """
    results = set()
    attempts = 0
    while len(results) < n and attempts < n * 20:
        results.add(generate_random_identity(style))
        attempts += 1

    return list(results)[:n]


# ── Unified Entry Point ───────────────────────────────────────────────────────

def generate_random_identity(style: str = "random") -> str:
    """
    Single function to generate a random identity.

    style options:
        "random"    – picks a random generator each time (default)
        "classic"   – SilentWolf342
        "codename"  – FrozenVortex
        "handle"    – dark_falcon_7
        "agent"     – HEX-JK7649
        "human"     – Jett Lockwood
        "title"     – The Crimson Leviathan
        "initials"  – SZCU
        "number"    – K61493
        "mixed"     – ArcaneDragon.R7
    """
    generators = {
        "classic":  generate_random_identity_classic,
        "codename": generate_codename,
        "handle":   generate_handle,
        "agent":    generate_agent_id,
        "human":    generate_human_name,
        "title":    generate_title_name,
        "initials": generate_initials_name,
        "number":   generate_number_name,
        "mixed":    generate_mixed_name,
    }
    fn = generators.get(style) or random.choice(list(generators.values()))
    return fn()


# ── Demo ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    styles = [
        "random", "classic", "codename", "handle", "agent",
        "human", "title", "initials", "number", "mixed",
    ]
    for s in styles:
        print(f"\n[{s.upper()}]")
        for _ in range(5):
            print(f"  {generate_random_identity(s)}")