#include <iostream>
#include <string>

int dobro(int n) { return n * 2; }

int fatorial(int n) {
    if (n <= 1) return 1;
    return n * fatorial(n - 1);
}

int main() {
    std::string nome = "Tadao";
    std::cout << "Ola, " << nome << "!\n";
    std::cout << 2500 * 3 << "\n";
    std::cout << dobro(21) << "\n";
    std::cout << fatorial(5) << "\n";

    int contador = 3;
    while (contador > 0) {
        std::cout << contador << "\n";
        contador--;
    }
    std::cout << "Fim!\n";
    return 0;
}
