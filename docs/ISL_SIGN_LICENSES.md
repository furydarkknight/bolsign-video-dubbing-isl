# ISL Sign Files & CWASA Licensing Matrix

> **Rule**: BolSign never invents ISL signs and never bundles sign files whose licence prohibits paid/commercial use. No `.sigml` sign files are committed in this repo until reviewed and approved.

## 1. Candidate Avatar Player & Standards

| Component | Source | Licence | Paid / Commercial Use | Conditions |
| --- | --- | --- | --- | --- |
| **CWASA Signing Avatars** (player runtime) | University of East Anglia (`vhg.cmp.uea.ac.uk`) | **CC BY-SA** (standard open release) | Allowed **only when accessed unmodified from UEA's hosted server** | Attribution + ShareAlike. Local hosting, custom integration, or extra avatars require contacting `cmp_virtualsigning@uea.ac.uk`. |
| **Standard CWASA Avatars** (`anna`, `marc`, `francoise`, `luna`, `siggi`) | UEA CWASA standard open release | **CC BY-SA** | Allowed under standard open terms | Other avatars in dev/example builds are evaluation-only. |
| **HamNoSys & SiGML** (notation / XML schema) | University of Hamburg / UEA | Open academic specification | Allowed for representation | Check individual parser/converter repository licences (MIT / Apache-2.0 / GPL). |

## 2. Candidate ISL Sign File / Dataset Sources

| Candidate Source | Content Type | Typical Licence | Paid Use Allowed? | Recommendation |
| --- | --- | --- | --- | --- |
| **Original commissioned ISL SiGML files** (verified by certified ISL interpreter) | `.sigml` files (waist-up, clear face & hands) | Proprietary / owned by BolSign | **Yes** | **Recommended for production.** Guarantees linguistic accuracy and clean commercial rights. |
| **CC BY 4.0** ISL datasets (e.g., Mendeley Data / verified open corpora) | Videos / gloss annotations | `CC BY 4.0` | **Yes** (with attribution) | Verify exact dataset licence page before converting to SiGML. |
| **CC BY-SA 4.0** ISL corpora / community SiGML repos | `.sigml` / gloss data | `CC BY-SA 4.0` | **Yes** (ShareAlike required) | Adaptations/derived `.sigml` files must remain CC BY-SA 4.0. |
| **MIT / Apache-2.0** GitHub ISL repositories | Code / scripts / small gloss lists | `MIT` / `Apache-2.0` | **Yes** | Check whether embedded video/image assets carry a separate licence. |
| **Academic NC datasets** (`CC BY-NC`, `CC BY-NC-ND`) | Videos / images / HamNoSys transcriptions | Non-Commercial | **No** | **DO NOT USE** in a paid product. |

## 3. Current Status in BolSign

- The ISL avatar panel (`frontend/src/components/ISLAvatarPanel.tsx`) is **optional and off by default**.
- It is clearly labelled: **"Beta: word-level signing, not a replacement for an interpreter."**
- While no commercially licensed `.sigml` files are approved, it renders a deterministic **placeholder rig** for ~110 English/Latin programming vocabulary slots and fingerspells unknown words.
- Non-Latin source text is marked **`unsupported`** with an explicit notice.
- To enable real CWASA rendering after approving licensed `.sigml` files:
  1. Place approved `.sigml` files under `frontend/public/sigml/<gloss>.sigml`.
  2. Configure the CWASA host URL via environment variable (either UEA's unmodified hosted server for CC BY-SA compliance, or a commercially licensed self-hosted CWASA instance).
