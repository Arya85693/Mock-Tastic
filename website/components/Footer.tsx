import Link from "next/link";

export function Footer() {
  return (
    <footer className="footer">
      <a className="to-top" href="#top">
        Back to top
      </a>
      <div className="footer-main">
        <div className="shell footer-cols">
          <div>
            <h2>Browse</h2>
            <Link href="/">All drinks</Link>
            <Link href="/?type=Mocktail">Mocktails</Link>
            <Link href="/?type=Cocktail">Cocktails</Link>
            <Link href="/?sort=rating">Top rated</Link>
          </div>
          <div>
            <h2>Your bar</h2>
            <Link href="/make">What I can make</Link>
            <Link href="/inventory">Inventory</Link>
            <Link href="/favorites">Favorites</Link>
            <Link href="/drinks/new">New recipe</Link>
          </div>
          <div className="footer-about">
            <h2>Mock-Tastic</h2>
            <p>A CS3200 project. Every drink, price, review and shelf here is read from and saved to MySQL.</p>
          </div>
        </div>
      </div>
    </footer>
  );
}
