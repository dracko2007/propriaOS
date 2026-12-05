def dobro(n)
  n * 2
end

def fatorial(n)
  return 1 if n <= 1
  n * fatorial(n - 1)
end

nome = "Tadao"
puts "Ola, #{nome}!"
puts 2500 * 3
puts dobro(21)
puts fatorial(5)

contador = 3
while contador > 0
  puts contador
  contador -= 1
end
puts "Fim!"
