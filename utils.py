import random

def generate_random_identity():
    adjectives = ["Silent", "Hidden", "Mysterious", "Secret", "Shadow", "Ghost"]
    animals = ["Fox", "Owl", "Wolf", "Tiger", "Eagle", "Bear", "Cat", "Hawk"]
    return f"{random.choice(adjectives)}{random.choice(animals)}{random.randint(100,999)}"
