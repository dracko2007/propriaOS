fn dobro(n: i32) -> i32 { n * 2 }

fn fatorial(n: i32) -> i32 {
    if n <= 1 { 1 } else { n * fatorial(n - 1) }
}

fn main() {
    let nome = "Tadao";
    println!("Ola, {}!", nome);
    println!("{}", 2500 * 3);
    println!("{}", dobro(21));
    println!("{}", fatorial(5));

    let mut contador = 3;
    while contador > 0 {
        println!("{}", contador);
        contador -= 1;
    }
    println!("Fim!");
}
