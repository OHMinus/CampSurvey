document.getElementById("attendance").addEventListener("click", clickHelper);
document.getElementById("attendances").style.display =  "none";
function clickHelper(e) {
    //不参加 : e.target.value == -1
    //部分参加 : e.target.value == 0
    //参加 : e.target.value == 1
    document.getElementById("forAttendees").style.display = e.target.value >= 0 ? "" : "none";
    document.getElementById("attendances").style.display =  e.target.value == 0 ? "" : "none";
}

document.getElementById("addingAnotherClubCamp").addEventListener("click",addItem);
document.getElementById("removeAnotherClubCamp").addEventListener("click",removeItem);

function addItem(){
    var ul = document.getElementById("anotherClubCamp");
    var template = ul.getElementsByTagName("li")[0];
    var clone = template.cloneNode(true);
    ul.appendChild(clone);
}

function removeItem(){
    var ul = document.getElementById("anotherClubCamp");
    var lis = ul.getElementsByTagName("li");
    if(lis.length > 1) {
        ul.removeChild(lis[lis.length - 1]);
    }
}