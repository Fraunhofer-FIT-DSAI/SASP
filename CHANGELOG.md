## Release 1.0.0 - open source
### Features:
- The tool has undergone wide ranging rewrites, for better future development and maintenance
- Import/Export across platforms has been standardized
- pm4py dependency replaced with own implementation
- Mediawiki is now write only and no longer a central component of the program
- Object creation improved with more stringent validation
- Quick links for creating new elements
- Archive functionality now allows the sharing of archived playbooks
- Playbook automation disabled for open source release
### Update Instructions:
- This version requires a fresh install of the tool
- Export all playbooks from the old version
- Delete old database file at ```tools/wiki-tool/db.sqlite3```
- Run the setup script ```tools/wiki-tool/setup.py```
- Import the playbooks back into the tool

## Release 1.1
### Features:
- Playbook Execution Functionality
  - Live BPMN diagram during execution
  - Connection to Hive
- Program can now run without a Mediawiki instance
- New BPMN layout algorithm
- Configuration for external components (Mediawiki, MISP, Hive) can now be changed in settings
### Update Instructions:
- Install new libraries via pip `pip install -r requirements.txt`
- Run `python SASP/manage.py migrate`
- Run `python SASP/manage.py make_default_user`

## Unreleased
### Security:
- The Django secret key is no longer stored in the repository. It is read from the environment variable `SASP_SECRET_KEY` or from `secret_key` in the section `[Django]` of `SASP/config/keys.ini`. If neither provides a key, a random key is created in `SASP/config/secret_key.txt` on the first start
- The key that was part of earlier versions is public and must not be used in any installation
### Update Instructions:
- No step is required. After the update the installation uses its own key, so all users have to log in again once
- Installations that are reachable by others should be updated and restarted, so that the published key is no longer in use
