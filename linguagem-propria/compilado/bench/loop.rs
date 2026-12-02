// Benchmark 1 em Rust: o mesmo algoritmo do loop.propria
fn main() {
    let mut soma: i64 = 0;
    let mut i: i64 = 0;
    while i < 300000 {
        soma += i;
        i += 1;
    }
    println!("{}", soma);
}
