# PowerShell one-click runner for Windows
pip install -r requirements.txt
if (Test-Path ".env") { Get-Content ".env" | foreach { if($_ -and $_.Substring(0,1) -ne "#"){ $name,$value = $_.split('='); setx $name $value } } }
python src/agent.py --since 7d --out dist
python src/build_momentum.py
python src/export_pdf_styled.py --md dist/weekly_linkedin_post.md --pdf dist/weekly_linkedin_post.pdf --brand config/brand.yml
python src/generate_first_comment.py
Write-Host "Done. See the dist folder."
