public class Exemplo {
    static int dobro(int n) {
        return n * 2;
    }

    static int fatorial(int n) {
        if (n <= 1) return 1;
        return n * fatorial(n - 1);
    }

    public static void main(String[] args) {
        String nome = "Tadao";
        System.out.println("Ola, " + nome + "!");
        System.out.println(2500 * 3);
        System.out.println(dobro(21));
        System.out.println(fatorial(5));

        int contador = 3;
        while (contador > 0) {
            System.out.println(contador);
            contador--;
        }
        System.out.println("Fim!");
    }
}
