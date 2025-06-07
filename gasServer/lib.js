function GetColNum(colName,head){
  var colNums = [];
  for(var value of head){
    colNums.push(value == null?null:colName.indexOf(value));
  }
  return colNums;
}

function GetExistFiles(remove = false){
  const folderId = PropertiesService.getScriptProperties().getProperty("CopyFile");
  var filelist = new Object();
  const files = DriveApp.getFolderById(folderId).getFiles();
  while (files.hasNext()) {
    const file = files.next();
    var editors = file.getEditors();
    if(editors.length == 0){
      console.log(`A${file.getName()} (${file.getId()}) is related to anyone,`);
      if(remove){
        file.setTrashed(true);
      }
      continue;
    }
    const mail = editors[0].getEmail();
    if(Object.keys(filelist).indexOf(mail)==-1){
      filelist[mail] = [mail,"",""];
    }
    if(file.getName().indexOf("参加") != -1){
      filelist[mail][1] = file.getId();
      console.log(`J${file.getName()} (${file.getId()}) @ ${filelist[mail][0]}`)
    }else if(file.getName().indexOf("アレルギー") != -1){
      filelist[mail][2] = file.getId();
      console.log(`A${file.getName()} (${file.getId()}) @ ${filelist[mail][0]}`)
    }
  }
  return filelist;
}

function MakeFile(templateId,name,address){
  const folderId = PropertiesService.getScriptProperties().getProperty("CopyFile");
  let file = DriveApp.getFileById(templateId);
  let fileName = file.getName().replace("名前",name);
  const destination = DriveApp.getFolderById(folderId);
  let newFile = file.makeCopy(fileName,destination);
  newFile.setSharing(DriveApp.Access.PRIVATE, DriveApp.Permission.EDIT);
  let editors = newFile.getEditors();
  for (let i = 0; i < editors.length; i++) {
    newFile.removeEditor(editors[i]);
  }
  newFile.addEditor(address);
  return newFile;
}

/* ① 行・列を入れ替える転置関数 */
const Transpose = a=> a[0].map((_, c) => a.map(r => r[c])); //