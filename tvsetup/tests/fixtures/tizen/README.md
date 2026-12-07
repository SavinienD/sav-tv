Témoins de signature Tizen (données de TEST, versionnées) : dossiers app/<cas>/ signés par le CLI
officiel Tizen (`tizen package -t wgt -s savtvtest`, copie isolée du CLI) avec le certificat auteur de
TEST jetable `test-author.p12` (mot de passe `testpass123`, créé pour ces tests, ne signe rien d'autre)
et le distributeur public « legacy » du SDK. official/<cas>/ = author-signature.xml + signature1.xml +
cli.wgt produits par le CLI. Icône = petit logo neutre. Régénérer : `python scripts/make_tizen_fixtures.py`.
