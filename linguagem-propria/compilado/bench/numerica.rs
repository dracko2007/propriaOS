// Benchmark 3 em Rust: o mesmo algoritmo do numerica.propria.
// fib recursivo puro; o fatorial de 50 nao cabe em u128, entao o Rust
// usa um bigint minimo (base 1e9, multiplicacao por inteiro pequeno) -
// o mesmo desenho do runtime da Propria compilada.

// Bigint minimo: membros em base 1e9, menos significativo primeiro.
struct Big {
    m: Vec<u32>,
}
impl Big {
    fn um() -> Big {
        Big { m: vec![1] }
    }
    fn mul_pequeno(&mut self, k: u32) {
        let mut carry: u64 = 0;
        for membro in self.m.iter_mut() {
            let cur = *membro as u64 * k as u64 + carry;
            *membro = (cur % 1_000_000_000) as u32;
            carry = cur / 1_000_000_000;
        }
        if carry > 0 {
            self.m.push(carry as u32);
        }
    }
    fn texto(&self) -> String {
        let mut s = format!("{}", self.m[self.m.len() - 1]);
        for i in (0..self.m.len() - 1).rev() {
            s += &format!("{:09}", self.m[i]);
        }
        s
    }
}

fn fib(n: i64) -> i64 {
    if n < 2 {
        return n;
    }
    fib(n - 1) + fib(n - 2)
}

fn main() {
    println!("{}", fib(28));
    let mut fat = Big::um();
    let mut i: u32 = 2;
    while i <= 50 {
        fat.mul_pequeno(i);
        i += 1;
    }
    println!("{}", fat.texto());
}
