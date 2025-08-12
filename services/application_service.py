import properties
from gcp import sheet, drive, mail

class ApplicationService:
    def CreateApplicationForm(lineId: str) -> str:
        """
        Creates an application form for a given user.

        Args:
            lineId (str): The LineID of the user.

        Returns:
            str: The URL of the newly created Google Sheet, or None if an error occurs.
        """
        try:
            # 1. Get user data from the Roster sheet
            userData = sheet.RosterEditor.GetRosterRecordAsDict(key="LineID", value=lineId)
            if not userData or "info" not in userData:
                print(f"Error: Could not find user with LineID: {lineId}")
                return None

            userInfo = userData.get("info", {})
            userName = userInfo.get("name")
            userEmail = userInfo.get("email")

            if not userName or not userEmail:
                print(f"Error: User {lineId} is missing name or email in the roster.")
                return None

            # 2. Construct the filename
            fileName = f"{properties.CAMP_NAME}【{userName}】（参加申込書）"

            # 3. Find or create the "application" folder in Google Drive
            applicationFolderName = "application"
            applicationFolder = drive.Drive.FindFolder(folder_name=applicationFolderName, parent_id=properties.rootID)

            if not applicationFolder:
                print(f"'{applicationFolderName}' folder not found, creating it...")
                folderId = drive.Drive.MakeDir(dirName=applicationFolderName, parentFolderId=[properties.rootID])
                if not folderId:
                    print(f"Error: Could not create the '{applicationFolderName}' folder.")
                    return None
            else:
                folderId = applicationFolder.get("id")

            # 4. Create the Google Sheet from the template inside the application folder
            newFile = drive.Drive.MakeFileFromTemplate(
                template_id=properties.TemplateID,
                parents=[folderId],
                file_name=fileName
            )

            if not newFile or "id" not in newFile:
                print("Error: Failed to create the Google Sheet from template.")
                return None

            newFileId = newFile.get("id")
            newFileUrl = f"https://docs.google.com/spreadsheets/d/{newFileId}"

            # 4. Share the new file with the user
            drive.Drive.AddPermissions(
                file_id=newFileId,
                user_email=userEmail
            )

            print(f"Successfully created and shared application form for {userName} at {newFileUrl}")

            # 5. Store the new file's URL in the Manager sheet
            sheet.SubmittionManager.UpdateValue(lineId, 'application_url', newFileUrl)

            print(f"Successfully created and shared application form for {userName} at {newFileUrl}")

            # 6. Return the URL of the new sheet
            return newFileUrl

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"An unexpected error occurred in CreateApplicationForm: {e}")
            return None

    def SubmitApplication(lineId: str) -> bool:
        """
        Processes the submission of an application form.

        Args:
            lineId (str): The LineID of the user submitting the form.

        Returns:
            bool: True if the submission was processed successfully, False otherwise.
        """
        try:
            # 1. Update the manager sheet to mark the application as submitted
            sheet.SubmittionManager.UpdateValue(lineId, 'application', True)

            # 2. Get user data to send a confirmation email
            userData = sheet.RosterEditor.GetRosterRecordAsDict(key="LineID", value=lineId)
            if not userData or "info" not in userData:
                print(f"Error: Could not find user with LineID: {lineId} to send confirmation email.")
                return False

            userInfo = userData.get("info", {})
            userEmail = userInfo.get("email")
            userName = userInfo.get("name")

            if not userEmail:
                print(f"Error: User {lineId} is missing email, cannot send confirmation.")
                return False

            # 3. Send a confirmation email
            subject = f"【{properties.CAMP_NAME}】参加申込書のご提出ありがとうございます"
            htmlBody = f"""
            <p>{userName}様</p>
            <p>この度は、{properties.CAMP_NAME}への参加申込書をご提出いただき、誠にありがとうございます。</p>
            <p>内容を確認し、追ってご連絡いたします。</p>
            <br/>
            <p>--</p>
            <p>千葉大学吹奏楽団</p>
            """

            # The source email address
            fromAddress = properties.ownerAddress

            message = mail.MailService.EmailMaker(
                source=fromAddress,
                to=userEmail,
                subject=subject,
                html=htmlBody
            )

            mail.MailService.MailSender(message)

            print(f"Successfully processed submission for {userName} and sent confirmation email.")
            return True

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"An unexpected error occurred in SubmitApplication: {e}")
            return False

    def CreateAllApplicationForms() -> dict:
        """
        Creates application forms for all eligible users.

        Returns:
            dict: A summary of the operation.
        """
        try:
            allUsers = sheet.RosterEditor.GetRosterAllRecordAsDict()
            successCount = 0
            errorCount = 0
            errorMessages = []

            eligibleUsers = [
                user for user in allUsers
                if user.get("info", {}).get("attendance") != '-1'
            ]

            print(f"Found {len(eligibleUsers)} eligible users to process.")

            for user in eligibleUsers:
                lineId = user.get("info", {}).get("id")
                if not lineId:
                    errorCount += 1
                    errorMessages.append("A user record was found without a LineID.")
                    continue

                try:
                    result = ApplicationService.CreateApplicationForm(lineId)
                    if result:
                        successCount += 1
                    else:
                        errorCount += 1
                        errorMessages.append(f"Failed to create form for LineID: {lineId}")
                except Exception as e:
                    errorCount += 1
                    errorMessages.append(f"An error occurred for LineID {lineId}: {e}")

            summary = {
                "successCount": successCount,
                "errorCount": errorCount,
                "totalEligible": len(eligibleUsers),
                "errors": errorMessages
            }
            print(f"Batch creation summary: {summary}")
            return summary

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"A critical error occurred in CreateAllApplicationForms: {e}")
            return {"error": "A critical error occurred during batch processing."}

    def GetApplicationData(lineId: str) -> dict:
        """
        Retrieves the application data (like the sheet URL) for a user.

        Args:
            lineId (str): The LineID of the user.

        Returns:
            dict: A dictionary containing user application data, or None.
        """
        try:
            # The manager sheet is updated by other services, but we need to read it directly
            # to get the URL. We can use the underlying gspread object for this.
            gc = sheet.ServiceAuthoricator.ServiceFactory(read_only=True)
            ss = gc.open_by_key(properties.MasterID)
            manager_sheet = ss.worksheet(properties.ManagerSheetName)

            # Find the user's row by LineID
            id_col_name = properties.ManagerLayout["id"]
            url_col_name = properties.ManagerLayout["application_url"]

            header = manager_sheet.row_values(1)
            try:
                id_col = header.index(id_col_name) + 1
                url_col = header.index(url_col_name) + 1
            except ValueError:
                print("Error: Could not find required columns in Manager sheet.")
                return None

            cell = manager_sheet.find(lineId, in_column=id_col)
            if not cell:
                print(f"User with LineID {lineId} not found in Manager sheet.")
                return None

            sheet_url = manager_sheet.cell(cell.row, url_col).value

            return {
                "line_id": lineId,
                "sheet_url": sheet_url
            }

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"An error occurred in GetApplicationData: {e}")
            return None
