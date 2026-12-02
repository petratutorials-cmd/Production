# Manual placement required (blocked by remote-write policy)

The Claude↔computer bridge refuses to write CI workflow files and `Makefile`
by name/location (they can execute code), so they were delivered here instead.
Move them into place yourself:

| File here                        | Move to                                   |
|----------------------------------|-------------------------------------------|
| `_pipeline_files/ci.yml`         | `.github/workflows/ci.yml`                |
| `_pipeline_files/deploy.yml`     | `.github/workflows/deploy.yml`            |
| `_pipeline_files/terraform.yml`  | `.github/workflows/terraform.yml`         |
| `_pipeline_files/Makefile.txt`   | `Makefile`  (drop the `.txt`)             |

PowerShell (run inside the Production folder):

```powershell
New-Item -ItemType Directory -Force .github\workflows | Out-Null
Move-Item _pipeline_files\ci.yml        .github\workflows\ci.yml        -Force
Move-Item _pipeline_files\deploy.yml    .github\workflows\deploy.yml    -Force
Move-Item _pipeline_files\terraform.yml .github\workflows\terraform.yml -Force
Move-Item _pipeline_files\Makefile.txt  Makefile                        -Force
Remove-Item _pipeline_files -Recurse -Force
```
