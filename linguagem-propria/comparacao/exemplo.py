def dobro(n):
    return n * 2

def fatorial(n):
    return 1 if n <= 1 else n * fatorial(n - 1)

nome = "Tadao"
print(f"Ola, {nome}!")
print(2500 * 3)
print(dobro(21))
print(fatorial(5))

contador = 3
while contador > 0:
    print(contador)
    contador -= 1
print("Fim!")
