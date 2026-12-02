// Benchmark 2 em Rust: o mesmo algoritmo do textos.propria
fn main() {
    let mut itens: Vec<String> = Vec::new();
    let mut i = 0;
    while i < 20000 {
        itens.push(format!("produto-{}-fino", i));
        i += 1;
    }
    let mut ordenados = itens.clone();
    ordenados.sort();
    println!("{}", ordenados.len());
    println!("{}", ordenados[0]);
    println!("{}", ordenados[19999]);
    let achou = ordenados.iter().any(|x| x == "produto-12345-fino");
    println!("{}", if achou { "verdadeiro" } else { "falso" });
    let mut total = 0usize;
    for item in &ordenados {
        total += item.chars().count();
    }
    println!("{}", total);
}
