function Cancel(){
    document.getElementById("modal-section").style.display = "none";
}

function ChengeHasAllergy(){

}

document.getElementById("calcel").addEventListener(Cancel);
document.getElementById("yes").addEventListener(ChengeHasAllergy);
Cancel();