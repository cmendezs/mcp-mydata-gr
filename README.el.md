# mcp-mydata-gr 🇬🇷

[English](README.md) | [Ελληνικά](README.el.md)

<!-- mcp-name: io.github.cmendezs/mcp-mydata-gr -->

![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)
[![PyPI version](https://img.shields.io/pypi/v/mcp-mydata-gr.svg)](https://pypi.org/project/mcp-mydata-gr/)
[![Python](https://img.shields.io/pypi/pyversions/mcp-mydata-gr.svg)](https://pypi.org/project/mcp-mydata-gr/)

## Εισαγωγή

Διακομιστής MCP σε Python για την ηλεκτρονική τιμολόγηση στην Ελλάδα με το **AADE myDATA
v2.0.2**. Δημιουργεί και ελέγχει XML `InvoicesDoc`, ελέγχει όσα επιστρέφει ένας πάροχος
ηλεκτρονικής τιμολόγησης και καλεί τις 18 μεθόδους των API της ΑΑΔΕ για χρήστες ERP και για το
ψηφιακό δελτίο αποστολής. Βασίζεται στη βιβλιοθήκη
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core).

**Ποιο κανάλι εκδίδει τι.** Σύμφωνα με τον ν. 4308/2014, όπως τροποποιήθηκε από τον ν.
5222/2025, και την απόφαση Α.1197/2026, τα εγχώρια τιμολόγια μεταξύ επιχειρήσεων, τα τιμολόγια
προς λήπτες εκτός ΕΕ (εκτός λιανικής) και τα τιμολόγια του δημόσιου τομέα θεωρούνται αυθεντικά
μόνο όταν εκδίδονται μέσω παρόχου ή της εφαρμογής `timologio`. Το πακέτο αφορά το καθεστώς από
την 1η Φεβρουαρίου 2027 και δεν υλοποιεί τίποτα για τη μεταβατική περίοδο. Για τα παραστατικά
αυτά προετοιμάζει το αρχείο και επαληθεύει το αποτέλεσμα. Η έκδοση γίνεται από τον πάροχό σας.

**Κατάσταση.** Όλες οι κλήσεις προς την ΑΑΔΕ έχουν δοκιμαστεί μόνο με προσομοιωμένες
απαντήσεις. Δεν έχει γίνει ακόμη δοκιμή στο περιβάλλον δοκιμών.

## Εγκατάσταση

```bash
uvx mcp-mydata-gr
```

```bash
git clone https://github.com/cmendezs/mcp-mydata-gr.git
cd mcp-mydata-gr
uv sync --all-extras
```

## Ρυθμίσεις

| Μεταβλητή | Απαιτείται | Σημασία |
|---|---|---|
| `MYDATA_USER_ID` | για κλήσεις στην ΑΑΔΕ | όνομα χρήστη myDATA (`aade-user-id`) |
| `MYDATA_SUBSCRIPTION_KEY` | για κλήσεις στην ΑΑΔΕ | κλειδί συνδρομής (`ocp-apim-subscription-key`) |
| `MYDATA_ENVIRONMENT` | όχι | `sandbox` (προεπιλογή) ή `production` |

Τα εργαλεία εκτός σύνδεσης λειτουργούν χωρίς διαπιστευτήρια.

## Ενσωμάτωση με το Claude Desktop

Προσθέστε στο αρχείο `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "your-aade-user-id",
        "MYDATA_SUBSCRIPTION_KEY": "your-subscription-key",
        "MYDATA_ENVIRONMENT": "sandbox"
      }
    }
  }
}
```

## Ενσωμάτωση με το Cursor

Προσθέστε το ίδιο μπλοκ σε ένα από τα δύο αρχεία και επαναφορτώστε το Cursor:

- Καθολικά: `~/.cursor/mcp.json`
- Ανά έργο: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "your-aade-user-id",
        "MYDATA_SUBSCRIPTION_KEY": "your-subscription-key",
        "MYDATA_ENVIRONMENT": "sandbox"
      }
    }
  }
}
```

## Ενσωμάτωση με το Kiro

Προσθέστε σε ένα από τα δύο αρχεία. Το Kiro φορτώνει ξανά τις ρυθμίσεις με την αποθήκευση.

- Καθολικά: `~/.kiro/settings/mcp.json`
- Χώρος εργασίας: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "${MYDATA_USER_ID}",
        "MYDATA_SUBSCRIPTION_KEY": "${MYDATA_SUBSCRIPTION_KEY}",
        "MYDATA_ENVIRONMENT": "sandbox"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Συμβουλή ασφαλείας: κρατήστε τα μυστικά εκτός αρχείου με τη σύνταξη `"VAR_NAME": "${VAR_NAME}"`.

## Διαθέσιμα εργαλεία

### Εκτός σύνδεσης

- `gr__get_supported_scope`: τι καλύπτει ο διακομιστής και τι μένει εκτός
- `gr__determine_issuing_channel`: ποιο κανάλι μπορεί να εκδώσει το παραστατικό: `erp_allowed`, `provider_only` ή `undetermined`, με τη νομική βάση
- `gr__build_invoice`: δημιουργεί και ελέγχει XML `InvoicesDoc`, προφίλ `provider` ή `erp`
- `gr__validate_invoice`: έλεγχος XSD και επιχειρησιακοί κανόνες εκτός σύνδεσης, με κωδικούς σφαλμάτων της ΑΑΔΕ
- `gr__list_classification_options`: κατηγορίες χαρακτηρισμού και τύποι Ε3 ανά είδος παραστατικού
- `gr__verify_provider_receipt`: ελέγχει ότι το παραστατικό που επιστράφηκε έχει ΜΑΡΚ και ότι κάθε στοιχείο του συμφωνεί με αυτό που δημιουργήθηκε
- `gr__render_qr_png`: απόδοση ενός `qrUrl` σε PNG

### Υποβολή

- `gr__submit_document`: SendInvoices, μόνο για παραστατικά που επιτρέπονται από το κανάλι ERP
- `gr__cancel_document`: CancelInvoice
- `gr__submit_income_classification`: SendIncomeClassification
- `gr__submit_expenses_classification`: SendExpensesClassification
- `gr__submit_payment_methods`: SendPaymentsMethod

### Ανάκτηση

- `gr__fetch_received_documents`: RequestDocs
- `gr__fetch_transmitted_documents`: RequestTransmittedDocs
- `gr__fetch_income`: RequestMyIncome
- `gr__fetch_expenses`: RequestMyExpenses
- `gr__fetch_vat_info`: RequestVatInfo
- `gr__fetch_e3_info`: RequestE3Info

### Ψηφιακό δελτίο αποστολής

- `gr__register_transfer`: RegisterTransfer
- `gr__confirm_delivery_outcome`: ConfirmDeliveryOutcome
- `gr__reject_delivery_note`: RejectDeliveryNote
- `gr__get_delivery_note_status`: GetDeliveryNoteStatus
- `gr__generate_group_qr`: GenerateGroupQRCode
- `gr__get_group_qr_details`: RequestGroupQRDetails
- `gr__confirm_delivery_return`: ConfirmDeliveryReturn

## Επιβεβαίωση και ασφάλεια

- Κάθε εργαλείο που μεταβάλλει δεδομένα στην ΑΑΔΕ επιστρέφει πρώτα `awaiting_confirmation`. Η
  δεύτερη κλήση περιλαμβάνει το διακριτικό, το οποίο δεσμεύεται με το συγκεκριμένο αίτημα και
  περιβάλλον.
- Οι υποβολές δεν επαναλαμβάνονται ποτέ αυτόματα. Η εκ νέου αποστολή πανομοιότυπου
  παραστατικού μέσω του ERP API ακυρώνει το προηγούμενο. Μετά από σφάλμα δικτύου ή διακομιστή,
  ή μετά από απάντηση που δεν μπορεί να διαβαστεί, το αποτέλεσμα αναφέρει `outcome: unknown`: ελέγξτε με την ΑΑΔΕ πριν στείλετε ξανά.
- Παραστατικό που εκδόθηκε μέσω παρόχου δεν ακυρώνεται με το `gr__cancel_document`
  (σφάλμα 249 της ΑΑΔΕ).

## Αρχιτεκτονική

Η κλάση `GRInvoice` κληρονομεί από την `InvoiceDocument` του `mcp_einvoicing_core.models`,
επειδή το myDATA δεν προέρχεται από το EN 16931. Ο έλεγχος XSD, ο πελάτης HTTP, η πύλη
επιβεβαίωσης, η δημιουργία QR και η σήμανση μη αξιόπιστου περιεχομένου προέρχονται από το core.
Τα σχήματα της ΑΑΔΕ χρησιμοποιούνται αυτούσια.

Υπάρχουν δύο προφίλ εξόδου. Το `provider` ελέγχεται με το
`InvoicesDoc-v2.0.2_aade_detailed.xsd`, απαιτεί κωδικό και περιγραφή είδους και δεν περιέχει
χαρακτηρισμούς. Το `erp` ελέγχεται με το `InvoicesDoc-v2.0.2.xsd`. Ο έλεγχος εκτός σύνδεσης
καλύπτει μέρος των κανόνων της ΑΑΔΕ, επομένως ένα έγκυρο αποτέλεσμα δεν σημαίνει αποδοχή.

Το προφίλ `erp` γράφει το `itemDescr` μόνο σε δελτία αποστολής, σε τιμολόγια που είναι και
δελτία αποστολής και σε παραστατικά tax free, γράφει το `itemCode` μόνο στις δύο πρώτες
περιπτώσεις και δεν γράφει τη διεύθυνση εκδότη από την Ελλάδα. Το πεδίο `warnings` του
αποτελέσματος αναφέρει τι παραλείφθηκε. Το προφίλ `provider` διατηρεί και τα τρία.

Δεν υποστηρίζονται ακόμη, και απορρίπτονται: οι τύποι 8.6, 10.1 και 10.2, τα τιμολόγια
καυσίμων και η μονάδα μέτρησης 7, των οποίων τα υποχρεωτικά στοιχεία δεν μπορούν να γραφτούν.
Οι χαρακτηρισμοί ΦΠΑ (`VAT_*`) αποστέλλονται όπως δίνονται και δεν ελέγχονται.

## Ουδετερότητα ως προς τους προμηθευτές

Ο διακομιστής υλοποιεί ο ίδιος το πρότυπο: δημιουργεί και ελέγχει το παραστατικό τοπικά και τα
διαπιστευτήριά σας παραμένουν στη δική σας υποδομή. Δεν είναι πελάτης κάποιας εμπορικής
πλατφόρμας τιμολόγησης. Για τα υποχρεωτικά τιμολόγια η έκδοση γίνεται από αδειοδοτημένο πάροχο,
στον οποίο ο διακομιστής παραδίδει ελεγμένο αρχείο. Οι κλήσεις ERP και δελτίου αποστολής
πηγαίνουν απευθείας στην ΑΑΔΕ.

## Υποστηριζόμενα πρότυπα

- myDATA REST API 2.0.2 (χρήστες ERP και ψηφιακό δελτίο αποστολής) και σχήματα XSD 2.0.2
- Άρθρα 14 και 15 του ν. 4308/2014, όπως τροποποιήθηκαν από τα άρθρα 239 και 240 του ν. 5222/2025
- Αποφάσεις Α.1197/2026 και Α.1198/2026

Δεν καλύπτονται: η διαβίβαση σε πάροχο, το API `myDataProvider`, η έξοδος EN 16931/Peppol για
τον δημόσιο τομέα και το `timologio`. Τα ανοιχτά ζητήματα καταγράφονται στο
[`specs/README.md`](specs/README.md).

## Δοκιμές

```bash
uv run pytest
```

## Συνεισφορά

Δείτε το [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## Άδεια χρήσης

Το έργο διανέμεται με την άδεια **Apache 2.0**: δείτε το [LICENSE](LICENSE). Για το ιστορικό
εκδόσεων δείτε το [CHANGELOG.md](CHANGELOG.md).
